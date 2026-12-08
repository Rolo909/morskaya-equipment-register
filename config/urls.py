from django.urls import path

from equipment import views


urlpatterns = [
    path("", views.home, name="home"),
    path("weather/", views.rostov_weather, name="rostov_weather"),
    path("equipment/new/", views.equipment_form, name="equipment_create"),
    path("equipment/<int:pk>/", views.equipment_detail, name="equipment_detail"),
    path("equipment/<int:pk>/edit/", views.equipment_form, name="equipment_edit"),
    path("equipment/<int:pk>/status/", views.equipment_status, name="equipment_status"),
    path("equipment/<int:pk>/label/", views.equipment_label, name="equipment_label"),
    path("equipment/<int:pk>/label/qr.png", views.equipment_qr, name="equipment_qr"),
    path("equipment/photos/<int:pk>/", views.equipment_photo, name="equipment_photo"),
]
