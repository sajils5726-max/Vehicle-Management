from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models


class Profile(models.Model):
    ROLE_CHOICES = [('customer', 'Customer'), ('mechanic', 'Mechanic'), ('admin', 'Administrator')]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='customer')
    phone_number = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    specialization = models.CharField(max_length=120, blank=True)
    experience_years = models.PositiveIntegerField(default=0)
    working_hours_start = models.TimeField(null=True, blank=True)
    working_hours_end = models.TimeField(null=True, blank=True)
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.user.username} ({self.get_role_display()})'


class Vehicle(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='vehicles')
    registration_number = models.CharField(max_length=30, unique=True)
    vehicle_type = models.CharField(max_length=40, default='Car')
    brand = models.CharField(max_length=80)
    model = models.CharField(max_length=80)
    manufacturing_year = models.PositiveIntegerField(default=2020)
    fuel_type = models.CharField(max_length=30, default='Petrol')
    description = models.TextField(blank=True)

    def __str__(self):
        return f'{self.brand} {self.model} ({self.registration_number})'


class Service(models.Model):
    CATEGORY_CHOICES = [
        ('General', 'General Service'),
        ('Engine', 'Engine Repair'),
        ('Brake', 'Brake Repair'),
        ('Electrical', 'Electrical Repair'),
        ('Suspension', 'Suspension & Alignment'),
        ('Other', 'Other Services'),
    ]
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='General')
    estimated_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    estimated_duration_hours = models.DecimalField(max_digits=5, decimal_places=1, default=1)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Booking(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'), ('Accepted', 'Accepted'), ('Vehicle Received', 'Vehicle Received'),
        ('Under Service', 'Under Service'), ('Repair Completed', 'Repair Completed'),
        ('Ready for Delivery', 'Ready for Delivery'), ('Completed', 'Completed'),
        ('Rejected', 'Rejected'), ('Cancelled', 'Cancelled'),
    ]
    booking_id = models.CharField(max_length=20, unique=True, blank=True)
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='customer_bookings')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name='bookings')
    service = models.ForeignKey(Service, on_delete=models.PROTECT, related_name='bookings')
    mechanic = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='mechanic_bookings')
    preferred_date = models.DateField()
    preferred_time = models.TimeField()
    problem_description = models.TextField(blank=True)
    repair_notes = models.TextField(blank=True)
    completed_work_details = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.booking_id:
            super().save(*args, **kwargs)
            self.booking_id = f'MF-{self.pk:05d}'
            return super().save(update_fields=['booking_id'])
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.booking_id or 'New booking'


class Payment(models.Model):
    METHOD_CHOICES = [('UPI', 'UPI'), ('Card', 'Card'), ('Net Banking', 'Net Banking'), ('Cash', 'Cash')]
    STATUS_CHOICES = [('Pending', 'Pending'), ('Paid', 'Paid')]
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='payment')
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments')
    service_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    labor_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    additional_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    payment_method = models.CharField(max_length=30, choices=METHOD_CHOICES, default='UPI')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    transaction_id = models.CharField(max_length=60, blank=True)
    payment_date = models.DateTimeField(null=True, blank=True)

    def recalculate(self):
        self.total_amount = (self.service_charges or Decimal('0')) + (self.labor_charges or Decimal('0')) + (self.additional_charges or Decimal('0'))


class ScheduleBlock(models.Model):
    mechanic = models.ForeignKey(User, on_delete=models.CASCADE, related_name='schedule_blocks')
    unavailable_date = models.DateField()
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['unavailable_date']
        unique_together = ('mechanic', 'unavailable_date')


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    message = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']
