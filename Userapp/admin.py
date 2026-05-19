from django.contrib import admin
from .models import User, Note, ContactMessage

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'is_active', 'is_blocked', 'otp_verified')
    list_filter = ('is_active', 'is_blocked', 'otp_verified')
    search_fields = ('username', 'email')

@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'category', 'status', 'submitted_at')
    list_filter = ('status', 'category')
    search_fields = ('title', 'user__username')

@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'submitted_at')
    list_filter = ('submitted_at',)
    search_fields = ('name', 'email', 'subject', 'message')
