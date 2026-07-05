from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("ask/", views.ask, name="ask"),
    path("documents/<int:pk>/", views.document_detail, name="document_detail"),
]
