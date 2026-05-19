import random
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.contrib.auth import get_user_model
from .forms import UserRegistrationForm, LoginForm, OTPVerificationForm, NoteUploadForm, ForgotPasswordRequestForm, ResetPasswordForm, ContactForm

User = get_user_model()

def register_user(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False  # User is inactive until OTP is verified
            user.set_password(form.cleaned_data['password'])
            
            # Generate 6-digit OTP
            otp_code = f"{random.randint(100000, 999999)}"
            user.otp = otp_code
            user.otp_verified = False
            user.save()
            
            # Send OTP via email
            subject = 'Your Batch App OTP Verification Code'
            from_email = 'noreply@batchapp.local'
            recipient_list = [user.email]
            
            # Render HTML content
            html_message = render_to_string('emails/otp_email.html', {
                'username': user.username,
                'otp_code': otp_code,
            })
            # Strip tags for a clean plain-text fallback
            text_message = strip_tags(html_message)
            
            try:
                email = EmailMultiAlternatives(
                    subject,
                    text_message,
                    from_email,
                    recipient_list
                )
                email.attach_alternative(html_message, "text/html")
                email.send()
                
                messages.success(request, 'Registration successful! An OTP code has been sent to your email.')
                request.session['verify_username'] = user.username
                return redirect('verify_otp')
            except Exception as e:
                messages.error(request, f'Failed to send OTP email: {str(e)}')
                user.delete() # clean up user if mail sending failed completely
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserRegistrationForm()
        
    return render(request, 'register.html', {'form': form})


def verify_otp(request):
    username = request.session.get('verify_username')
    if not username:
        messages.error(request, 'No verification session active. Please register or login.')
        return redirect('register')
        
    try:
        user = User.objects.get(username=username)
    except User.DoesNotExist:
        messages.error(request, 'User not found.')
        return redirect('register')

    if request.method == 'POST':
        form = OTPVerificationForm(request.POST)
        if form.is_valid():
            entered_otp = form.cleaned_data['otp']
            if user.otp == entered_otp:
                user.is_active = True
                user.otp_verified = True
                user.otp = None  # Clear OTP after verification
                user.save()
                
                # Automatically login user
                login(request, user)
                
                # Clear session verification key
                del request.session['verify_username']
                
                messages.success(request, f'Account successfully verified! Welcome to your dashboard, {user.username}.')
                return redirect('dashboard')
            else:
                messages.error(request, 'Invalid OTP code. Please check your email and try again.')
    else:
        form = OTPVerificationForm()
        
    return render(request, 'verify_otp.html', {'form': form})


def login_user(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                if user.is_blocked:
                    messages.error(request, 'Your account has been blocked by the administrator. Please contact support.')
                elif not user.otp_verified:
                    messages.warning(request, 'Your account email is not verified. An OTP code was sent previously.')
                    # Regenerate OTP and send
                    otp_code = f"{random.randint(100000, 999999)}"
                    user.otp = otp_code
                    user.save()
                    
                    # Render HTML content
                    html_message = render_to_string('emails/otp_email.html', {
                        'username': user.username,
                        'otp_code': otp_code,
                    })
                    text_message = strip_tags(html_message)
                    
                    try:
                        email = EmailMultiAlternatives(
                            'Your Batch App OTP Verification Code',
                            text_message,
                            'noreply@batchapp.local',
                            [user.email]
                        )
                        email.attach_alternative(html_message, "text/html")
                        email.send()
                    except Exception as e:
                        messages.error(request, f'Failed to send OTP email: {str(e)}')
                        
                    request.session['verify_username'] = user.username
                    return redirect('verify_otp')
                else:
                    login(request, user)
                    messages.success(request, f'Successfully logged in as {username}.')
                    return redirect('dashboard')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
        
    return render(request, 'login.html', {'form': form})


@login_required
def logout_user(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')


@login_required
def dashboard(request):
    # Fetch all notes submitted by this user, ordered by most recent
    notes = request.user.notes.all().order_by('-submitted_at')
    return render(request, 'dashboard.html', {'notes': notes})


@login_required
def upload_note(request):
    if request.method == 'POST':
        form = NoteUploadForm(request.POST, request.FILES)
        if form.is_valid():
            note = form.save(commit=False)
            note.user = request.user
            note.status = 'Pending'  # default status
            note.save()
            messages.success(request, 'Your notes have been successfully uploaded and are now pending admin review!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = NoteUploadForm()
        
    return render(request, 'upload_note.html', {'form': form})


def forgot_password(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = ForgotPasswordRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            user = User.objects.get(email=email)
            
            # Generate new 6-digit OTP code for password reset
            otp_code = f"{random.randint(100000, 999999)}"
            user.otp = otp_code
            user.save()
            
            # Render and send beautiful HTML password reset email
            html_message = render_to_string('emails/password_reset_email.html', {
                'username': user.username,
                'otp': otp_code,
            })
            text_message = strip_tags(html_message)
            
            try:
                email_obj = EmailMultiAlternatives(
                    'Reset Your Password - BATCH.APP',
                    text_message,
                    'noreply@batchapp.local',
                    [user.email]
                )
                email_obj.attach_alternative(html_message, "text/html")
                email_obj.send()
                messages.success(request, 'A secure 6-digit reset code has been sent to your email.')
            except Exception as e:
                messages.error(request, f'Failed to send password reset email: {str(e)}')
                
            # Store the reset email in session for security verification on the next step
            request.session['reset_email'] = user.email
            return redirect('reset_password_verify')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ForgotPasswordRequestForm()
        
    return render(request, 'forgot_password.html', {'form': form})


def reset_password_verify(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    # Security check: must have a valid reset email session key
    reset_email = request.session.get('reset_email')
    if not reset_email:
        messages.error(request, 'Session expired or unauthorized request. Please start the password reset process again.')
        return redirect('forgot_password')
        
    try:
        user = User.objects.get(email=reset_email)
    except User.DoesNotExist:
        messages.error(request, 'User no longer exists.')
        return redirect('forgot_password')
    
    if request.method == 'POST':
        form = ResetPasswordForm(request.POST)
        if form.is_valid():
            otp_entered = form.cleaned_data['otp']
            new_password = form.cleaned_data['new_password']
            
            # Verify OTP
            if user.otp == otp_entered:
                user.set_password(new_password)
                user.otp = None  # Clear OTP code
                user.save()
                
                # Clear session keys securely
                if 'reset_email' in request.session:
                    del request.session['reset_email']
                    
                messages.success(request, 'Your password has been successfully reset! You can now log in with your new password.')
                return redirect('login')
            else:
                messages.error(request, 'Invalid or expired verification code.')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ResetPasswordForm()
        
    return render(request, 'reset_password_verify.html', {'form': form, 'reset_email': reset_email})


def about(request):
    return render(request, 'about.html')


from .models import ContactMessage

def contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            email = form.cleaned_data['email']
            subject = form.cleaned_data['subject']
            message = form.cleaned_data['message']
            
            # Save to Admin Panel Database
            ContactMessage.objects.create(
                name=name,
                email=email,
                subject=subject,
                message=message
            )
            
            # Send Beautiful Thank You Email
            html_message = render_to_string('emails/contact_thank_you_email.html', {
                'name': name,
                'subject': subject,
                'message': message,
            })
            text_message = strip_tags(html_message)
            
            try:
                email_msg = EmailMultiAlternatives(
                    f'Thank You for Contacting Us - {subject}',
                    text_message,
                    'noreply@batchapp.local',
                    [email]
                )
                email_msg.attach_alternative(html_message, "text/html")
                email_msg.send()
                messages.success(request, 'Thank you for contacting us! Your message has been received and a confirmation email has been sent to you.')
            except Exception as e:
                messages.warning(request, 'Your message was saved, but we could not send a confirmation email at this time.')
                
            return redirect('contact')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ContactForm()
    return render(request, 'contact.html', {'form': form})

