from django.urls import path

from .views import available_appointments, chat_process, conversation_detail, whatsapp_webhook

urlpatterns = [
    path("webhook/whatsapp", whatsapp_webhook, name="whatsapp-webhook"),
    path("chat/process", chat_process, name="chat-process"),
    path("conversations/<int:conversation_id>", conversation_detail, name="conversation-detail"),
    path("appointments/available", available_appointments, name="appointments-available"),
]
