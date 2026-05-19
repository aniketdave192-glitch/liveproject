from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()

class AdminDeleteUserTest(TestCase):
    def setUp(self):
        # Create an admin user
        self.admin_user = User.objects.create_superuser(
            username='adminuser',
            email='admin@example.com',
            password='AdminPassword123!'
        )
        
        # Create a regular client user
        self.client_user = User.objects.create_user(
            username='clientuser',
            email='client@example.com',
            password='ClientPassword123!'
        )

    def test_regular_user_cannot_delete_client(self):
        # Log in as a standard regular user
        self.client.login(username='clientuser', password='ClientPassword123!')
        
        # Attempt to delete the regular user itself or another user
        response = self.client.get(reverse('delete_user', args=[self.client_user.id]))
        
        # Regular user should be redirected to the login page because of user_passes_test
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)
        
        # Verify that the user was NOT deleted
        self.assertTrue(User.objects.filter(id=self.client_user.id).exists())

    def test_admin_can_delete_client(self):
        # Log in as admin
        self.client.login(username='adminuser', password='AdminPassword123!')
        
        # Admin deletes the client user
        response = self.client.get(reverse('delete_user', args=[self.client_user.id]))
        
        # Admin should be redirected back to the admin dashboard
        self.assertRedirects(response, reverse('admin_dashboard'))
        
        # Verify that the client user has been permanently deleted
        self.assertFalse(User.objects.filter(id=self.client_user.id).exists())
        
        # Verify that the admin user still exists
        self.assertTrue(User.objects.filter(id=self.admin_user.id).exists())


from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from Userapp.models import Note

class AdminNoteModerationTest(TestCase):
    def setUp(self):
        # Create an admin user
        self.admin_user = User.objects.create_superuser(
            username='adminuser',
            email='admin@example.com',
            password='AdminPassword123!'
        )
        
        # Create a client user
        self.client_user = User.objects.create_user(
            username='clientuser',
            email='client@example.com',
            password='ClientPassword123!'
        )
        
        # Create a pending note
        self.note = Note.objects.create(
            user=self.client_user,
            title='Machine Learning 101',
            description='Intro to ML and algorithms.',
            category='Technology',
            file=SimpleUploadedFile("ml_intro.pdf", b"pdf content here", content_type="application/pdf"),
            status='Pending'
        )

    def test_unauthorized_user_cannot_moderate_note(self):
        # Log in as normal client
        self.client.login(username='clientuser', password='ClientPassword123!')
        
        # Attempt to approve
        response = self.client.get(reverse('approve_note', args=[self.note.id]))
        self.assertEqual(response.status_code, 302) # Redirected (access denied)
        
        # Check database: status is still Pending
        self.note.refresh_from_db()
        self.assertEqual(self.note.status, 'Pending')

    def test_admin_can_approve_note_sends_email(self):
        # Log in as admin
        self.client.login(username='adminuser', password='AdminPassword123!')
        
        # Clear outbox
        mail.outbox.clear()
        
        # Approve the note
        response = self.client.get(reverse('approve_note', args=[self.note.id]))
        
        # Verify redirect
        self.assertRedirects(response, reverse('admin_dashboard'))
        
        # Verify status updated to Approved
        self.note.refresh_from_db()
        self.assertEqual(self.note.status, 'Approved')
        
        # Verify email was sent
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.subject, 'Notes Approved: "Machine Learning 101"')
        self.assertEqual(email.to, ['client@example.com'])
        
        # Verify HTML content of approval email
        html_content, content_type = email.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        self.assertIn('Approved', html_content)
        self.assertIn('Machine Learning 101', html_content)
        self.assertIn('clientuser', html_content)
        self.assertIn('Congratulations', html_content)
        
    def test_admin_can_reject_note_sends_email(self):
        # Log in as admin
        self.client.login(username='adminuser', password='AdminPassword123!')
        
        # Clear outbox
        mail.outbox.clear()
        
        # Reject the note
        response = self.client.get(reverse('reject_note', args=[self.note.id]))
        
        # Verify redirect
        self.assertRedirects(response, reverse('admin_dashboard'))
        
        # Verify status updated to Rejected
        self.note.refresh_from_db()
        self.assertEqual(self.note.status, 'Rejected')
        
        # Verify email was sent
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.subject, 'Notes Review Update: "Machine Learning 101"')
        self.assertEqual(email.to, ['client@example.com'])
        
        # Verify HTML content of rejection email
        html_content, content_type = email.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        self.assertIn('Rejected', html_content)
        self.assertIn('Machine Learning 101', html_content)
        self.assertIn('clientuser', html_content)
        self.assertIn('We regret to inform you', html_content)
