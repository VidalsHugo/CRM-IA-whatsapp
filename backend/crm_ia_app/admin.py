from django.contrib import admin

from .models import Appointment, Conversation, Customer, KnowledgeBase, Message, Ticket


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("id", "phone", "name", "email", "created_at", "updated_at")
    search_fields = ("phone", "name", "email")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "status", "started_at", "last_message_at", "updated_at")
    list_filter = ("status",)
    search_fields = ("customer__phone", "customer__name")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "customer", "direction", "created_at")
    list_filter = ("direction",)
    search_fields = ("content", "customer__phone")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "status", "priority", "created_at", "updated_at")
    list_filter = ("status", "priority")
    search_fields = ("title", "customer__phone", "customer__name")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "status", "scheduled_at", "created_at", "updated_at")
    list_filter = ("status",)
    search_fields = ("customer__phone", "customer__name")


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "source", "created_at")
    search_fields = ("title", "source")
