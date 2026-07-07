from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import *


@admin.register(SchoolUser)
class SchoolUserAdmin(UserAdmin):
    # Fields to display in the list view
    list_display = ('email', 'school_name', 'school_id', 'is_active', 'is_staff', 'created_on')
    list_filter = ('is_active', 'is_staff', 'created_on')
    search_fields = ('email', 'school_name', 'school_id')
    ordering = ('-created_on',)

    # Fields shown when editing a user
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('School Info', {'fields': ('school_name', 'school_id')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'created_on')}),
    )

    # Fields shown when adding a new user from admin
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'school_name', 'password1', 'password2', 'is_active', 'is_staff'),
        }),
    )

    readonly_fields = ('school_id', 'created_on')  # Prevent editing these fields

admin.site.register(SchoolClass)  
admin.site.register(SchoolSubscription)
