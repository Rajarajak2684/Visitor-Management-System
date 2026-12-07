from django.contrib import admin
from .models import VisitorType

# Register your models here.
@admin.register(VisitorType)
class VisitorTypeAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'visitor_type_name',
        'description',
        'status',
        'created_at'
    )

    list_filter = ('status',)

    search_fields = ('visitor_type_name',)

    list_editable = ('status',)