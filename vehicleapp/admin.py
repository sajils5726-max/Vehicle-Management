from django.contrib import admin

from .models import Booking, Notification, Payment, Profile, ScheduleBlock, Service, Vehicle


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'phone_number', 'is_available')
    list_filter = ('role', 'is_available')
    search_fields = ('user__username', 'user__email')


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ('registration_number', 'brand', 'model', 'user', 'vehicle_type')
    search_fields = ('registration_number', 'brand', 'model', 'user__username')


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'estimated_cost', 'estimated_duration_hours', 'is_active')
    list_filter = ('category', 'is_active')
    search_fields = ('name', 'description')


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('booking_id', 'customer', 'vehicle', 'service', 'mechanic', 'status', 'preferred_date')
    list_filter = ('status', 'preferred_date')
    search_fields = ('booking_id', 'customer__username', 'vehicle__registration_number')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('booking', 'customer', 'total_amount', 'status', 'payment_method', 'payment_date')
    list_filter = ('status', 'payment_method')


admin.site.register(ScheduleBlock)
admin.site.register(Notification)
