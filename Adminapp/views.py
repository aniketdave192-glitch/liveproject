from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from .forms import AdminUserEditForm
from Userapp.models import Note

User = get_user_model()

# Helper function to check if the user is a superuser
def superuser_required(user):
    return user.is_authenticated and user.is_superuser

@user_passes_test(superuser_required, login_url='login')
def admin_dashboard(request):
    # Fetch all registered users excluding superusers
    users = User.objects.filter(is_superuser=False).order_by('-date_joined')
    pending_notes = Note.objects.filter(status='Pending').order_by('-submitted_at')
    notes_history = Note.objects.exclude(status='Pending').order_by('-updated_at')
    return render(request, 'admin_dashboard.html', {
        'users': users,
        'pending_notes': pending_notes,
        'notes_history': notes_history,
    })

@user_passes_test(superuser_required, login_url='login')
def toggle_block_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.is_blocked = not user.is_blocked
    user.save()
    
    if user.is_blocked:
        messages.success(request, f'User {user.username} has been blocked successfully.')
    else:
        messages.success(request, f'User {user.username} has been unblocked successfully.')
        
    return redirect('admin_dashboard')

@user_passes_test(superuser_required, login_url='login')
def edit_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        form = AdminUserEditForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Information for {user.username} has been updated.')
            return redirect('admin_dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = AdminUserEditForm(instance=user)
        
    return render(request, 'edit_user.html', {'form': form, 'edit_user': user})


@user_passes_test(superuser_required, login_url='login')
def delete_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    username = user.username
    user.delete()
    messages.success(request, f'User @{username} has been permanently deleted.')
    return redirect('admin_dashboard')


@user_passes_test(superuser_required, login_url='login')
def approve_note(request, note_id):
    note = get_object_or_404(Note, id=note_id)
    note.status = 'Approved'
    note.save()
    
    # Render and send beautiful HTML confirmation email
    subject = f'Notes Approved: "{note.title}"'
    html_message = render_to_string('emails/note_status_email.html', {
        'username': note.user.username,
        'note_title': note.title,
        'note_category': note.category,
        'status': 'Approved',
    })
    text_message = strip_tags(html_message)
    
    try:
        email = EmailMultiAlternatives(
            subject,
            text_message,
            'noreply@batchapp.local',
            [note.user.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send()
        messages.success(request, f'Notes "{note.title}" successfully APPROVED. Email notification sent to @{note.user.username}.')
    except Exception as e:
        messages.warning(request, f'Notes "{note.title}" was approved, but confirmation email failed: {str(e)}')
        
    return redirect('admin_dashboard')


@user_passes_test(superuser_required, login_url='login')
def reject_note(request, note_id):
    note = get_object_or_404(Note, id=note_id)
    note.status = 'Rejected'
    note.save()
    
    # Render and send beautiful HTML confirmation email
    subject = f'Notes Review Update: "{note.title}"'
    html_message = render_to_string('emails/note_status_email.html', {
        'username': note.user.username,
        'note_title': note.title,
        'note_category': note.category,
        'status': 'Rejected',
    })
    text_message = strip_tags(html_message)
    
    try:
        email = EmailMultiAlternatives(
            subject,
            text_message,
            'noreply@batchapp.local',
            [note.user.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send()
        messages.success(request, f'Notes "{note.title}" was REJECTED. Email notification sent to @{note.user.username}.')
    except Exception as e:
        messages.warning(request, f'Notes "{note.title}" was rejected, but confirmation email failed: {str(e)}')
        
    return redirect('admin_dashboard')

