from django.test import TestCase
from django.core import mail
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()

class OTPEmailTest(TestCase):
    def test_registration_sends_html_otp_email(self):
        # Trigger register_user view POST
        response = self.client.post(reverse('register'), {
            'username': 'testuser',
            'email': 'testuser@example.com',
            'first_name': 'Test',
            'last_name': 'User',
            'password': 'StrongPassword123!',
            'confirm_password': 'StrongPassword123!',
        })
        
        # Verify user created but inactive
        user = User.objects.get(username='testuser')
        self.assertFalse(user.is_active)
        self.assertFalse(user.otp_verified)
        self.assertIsNotNone(user.otp)
        
        # Verify redirect to verify-otp
        self.assertRedirects(response, reverse('verify_otp'))
        
        # Verify one email was sent
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        
        # Verify subject, sender and recipient
        self.assertEqual(email.subject, 'Your Batch App OTP Verification Code')
        self.assertEqual(email.to, ['testuser@example.com'])
        
        # Verify email has HTML alternative
        self.assertEqual(len(email.alternatives), 1)
        html_content, content_type = email.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        
        # Verify HTML contains the OTP code, username, and branding
        self.assertIn(user.otp, html_content)
        self.assertIn('testuser', html_content)
        self.assertIn('BATCH.APP', html_content)
        
        # Verify plain-text fallback contains the OTP code
        self.assertIn(user.otp, email.body)

    def test_unverified_login_resends_html_otp_email(self):
        # Create an unverified user
        user = User.objects.create_user(
            username='unverifieduser',
            email='unverified@example.com',
            password='StrongPassword123!',
            is_active=True
        )
        user.otp = '123456'
        user.otp_verified = False
        user.save()
        
        # Clear outbox from user creation (if any)
        mail.outbox.clear()
        
        # Try to log in
        response = self.client.post(reverse('login'), {
            'username': 'unverifieduser',
            'password': 'StrongPassword123!',
        })
        
        # Verify redirect to verify_otp
        self.assertRedirects(response, reverse('verify_otp'))
        
        # Refresh user from database to get regenerated OTP
        user.refresh_from_db()
        self.assertNotEqual(user.otp, '123456') # New OTP code generated
        
        # Verify email sent
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        
        self.assertEqual(email.subject, 'Your Batch App OTP Verification Code')
        self.assertEqual(email.to, ['unverified@example.com'])
        
        # Verify HTML contains new OTP
        html_content, content_type = email.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        self.assertIn(user.otp, html_content)
        self.assertIn('unverifieduser', html_content)


from django.core.files.uploadedfile import SimpleUploadedFile
from Userapp.models import Note

class NoteUploadTest(TestCase):
    def setUp(self):
        # Create a verified user
        self.user = User.objects.create_user(
            username='verifiedclient',
            email='verified@example.com',
            password='Password123!',
            is_active=True,
            otp_verified=True
        )
        
    def test_authenticated_user_can_upload_note(self):
        # Log in
        self.client.login(username='verifiedclient', password='Password123!')
        
        # Mock file upload
        test_file = SimpleUploadedFile("sample_notes.pdf", b"this is the file content", content_type="application/pdf")
        
        # Upload note
        response = self.client.post(reverse('upload_note'), {
            'title': 'Quantum Physics Notes',
            'description': 'Advanced lectures on quantum computing.',
            'category': 'Science',
            'file': test_file
        })
        
        # Verify redirect to dashboard
        self.assertRedirects(response, reverse('dashboard'))
        
        # Verify database record exists
        self.assertEqual(Note.objects.count(), 1)
        note = Note.objects.first()
        self.assertEqual(note.title, 'Quantum Physics Notes')
        self.assertEqual(note.description, 'Advanced lectures on quantum computing.')
        self.assertEqual(note.category, 'Science')
        self.assertEqual(note.status, 'Pending') # Default status is Pending
        self.assertEqual(note.user, self.user)


class UserPasswordResetTest(TestCase):
    def setUp(self):
        # Create a registered client user
        self.user = User.objects.create_user(
            username='resetclient',
            email='reset@example.com',
            password='OldPassword123!',
            is_active=True,
            otp_verified=True
        )

    def test_forgot_password_rejects_unregistered_email(self):
        response = self.client.post(reverse('forgot_password'), {
            'email': 'nonexistent@example.com'
        })
        self.assertEqual(response.status_code, 200) # Form re-rendered
        self.assertFormError(response, 'form', 'email', 'No registered user has this email address.')
        self.assertEqual(len(mail.outbox), 0)

    def test_forgot_password_sends_html_reset_email(self):
        response = self.client.post(reverse('forgot_password'), {
            'email': 'reset@example.com'
        })
        
        # Verify redirect to reset_password_verify
        self.assertRedirects(response, reverse('reset_password_verify'))
        
        # Verify user has generated OTP code in db
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.otp)
        self.assertEqual(len(self.user.otp), 6)
        
        # Verify email sent
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.subject, 'Reset Your Password - BATCH.APP')
        self.assertEqual(email.to, ['reset@example.com'])
        
        # Verify HTML contains OTP and brand
        html_content, content_type = email.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        self.assertIn(self.user.otp, html_content)
        self.assertIn('resetclient', html_content)
        self.assertIn('BATCH.APP', html_content)

    def test_reset_password_verify_rejects_invalid_otp(self):
        # Trigger forgot password to set session reset_email and generate OTP
        self.client.post(reverse('forgot_password'), {'email': 'reset@example.com'})
        
        # Clear outbox
        mail.outbox.clear()
        
        # Attempt verify with invalid OTP
        response = self.client.post(reverse('reset_password_verify'), {
            'otp': '999999',
            'new_password': 'NewPassword123!',
            'confirm_new_password': 'NewPassword123!'
        })
        self.assertEqual(response.status_code, 200) # Form re-rendered
        
        # Verify password is NOT updated in db
        self.user.refresh_from_db()
        self.assertFalse(self.user.check_password('NewPassword123!'))

    def test_reset_password_verify_rejects_password_mismatch(self):
        # Trigger forgot password to set session reset_email and generate OTP
        self.client.post(reverse('forgot_password'), {'email': 'reset@example.com'})
        self.user.refresh_from_db()
        
        # Attempt verify with mismatching passwords
        response = self.client.post(reverse('reset_password_verify'), {
            'otp': self.user.otp,
            'new_password': 'NewPassword123!',
            'confirm_new_password': 'DifferentPassword123!'
        })
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response, 'form', None, 'New passwords do not match.')

    def test_reset_password_verify_success_resets_password(self):
        # Trigger forgot password to set session reset_email and generate OTP
        self.client.post(reverse('forgot_password'), {'email': 'reset@example.com'})
        self.user.refresh_from_db()
        otp = self.user.otp
        
        # Verify success reset
        response = self.client.post(reverse('reset_password_verify'), {
            'otp': otp,
            'new_password': 'NewPassword123!',
            'confirm_new_password': 'NewPassword123!'
        })
        
        # Verify redirect to login
        self.assertRedirects(response, reverse('login'))
        
        # Verify password is updated in db, and otp cleared
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewPassword123!'))
        self.assertIsNone(self.user.otp)
        
        # Verify session is cleaned up
        self.assertNotIn('reset_email', self.client.session)
