from django.urls import path
from . import views

urlpatterns = [
    path('admin-panel/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-panel/toggle-block/<int:user_id>/', views.toggle_block_user, name='toggle_block_user'),
    path('admin-panel/edit-user/<int:user_id>/', views.edit_user, name='edit_user'),
    path('admin-panel/delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    path('admin-panel/approve-note/<int:note_id>/', views.approve_note, name='approve_note'),
    path('admin-panel/reject-note/<int:note_id>/', views.reject_note, name='reject_note'),
]
