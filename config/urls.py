from django.urls import path

from equipment import views


urlpatterns = [
    path("", views.home, name="home"),
    path("weather/", views.rostov_weather, name="rostov_weather"),
    path("equipment/new/", views.equipment_form, name="equipment_create"),
    path("equipment/<int:pk>/", views.equipment_detail, name="equipment_detail"),
    path("equipment/<int:pk>/edit/", views.equipment_form, name="equipment_edit"),
    path("equipment/photos/<int:pk>/", views.equipment_photo, name="equipment_photo"),
]
