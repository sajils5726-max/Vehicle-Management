from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from vehicleapp.models import Booking, Payment, Profile, Service, Vehicle


class Command(BaseCommand):
    help = 'Create or refresh local demo data for MechanicFlow.'

    def handle(self, *args, **options):
        admin, _ = User.objects.get_or_create(username='admin', defaults={'email': 'admin@example.com', 'is_staff': True, 'is_superuser': True})
        admin.is_staff = True
        admin.is_superuser = True
        admin.set_password('Admin@123')
        admin.save()
        Profile.objects.update_or_create(user=admin, defaults={'role': 'admin'})

        customer, _ = User.objects.get_or_create(username='customer', defaults={'email': 'customer@example.com', 'first_name': 'Demo', 'last_name': 'Customer'})
        customer.set_password('Customer@123')
        customer.save()
        Profile.objects.update_or_create(user=customer, defaults={'role': 'customer', 'phone_number': '+91 9876543210', 'address': 'Bengaluru, India'})

        mechanic, _ = User.objects.get_or_create(username='mechanic', defaults={'email': 'mechanic@example.com', 'first_name': 'Demo', 'last_name': 'Mechanic'})
        mechanic.set_password('Mechanic@123')
        mechanic.save()
        Profile.objects.update_or_create(user=mechanic, defaults={'role': 'mechanic', 'phone_number': '+91 9876500000', 'specialization': 'Engine and diagnostics', 'experience_years': 8, 'is_available': True})

        services = [
            ('Periodic Service', 'General', Decimal('1800'), Decimal('2.0'), 'Oil, filter, fluid, and general safety inspection.'),
            ('Brake Inspection', 'Brake', Decimal('1200'), Decimal('1.5'), 'Brake system inspection with adjustment recommendations.'),
            ('Engine Diagnostics', 'Engine', Decimal('2500'), Decimal('3.0'), 'Computer diagnostics and detailed engine health report.'),
            ('AC Service', 'Electrical', Decimal('2200'), Decimal('2.5'), 'Air-conditioning inspection, cleaning, and performance check.'),
        ]
        for name, category, cost, hours, description in services:
            Service.objects.update_or_create(name=name, defaults={'category': category, 'estimated_cost': cost, 'estimated_duration_hours': hours, 'description': description, 'is_active': True})

        vehicle, _ = Vehicle.objects.get_or_create(user=customer, registration_number='KA01MF0001', defaults={'vehicle_type': 'Car', 'brand': 'Toyota', 'model': 'Corolla', 'manufacturing_year': 2021, 'fuel_type': 'Petrol', 'description': 'Demo customer vehicle'})
        service = Service.objects.get(name='Periodic Service')
        booking, created = Booking.objects.get_or_create(customer=customer, vehicle=vehicle, service=service, preferred_date=date.today() + timedelta(days=1), defaults={'mechanic': mechanic, 'preferred_time': time(10, 0), 'problem_description': 'Routine maintenance and inspection', 'status': 'Accepted'})
        if created:
            Payment.objects.create(booking=booking, customer=customer, service_charges=service.estimated_cost, labor_charges=Decimal('500'), total_amount=service.estimated_cost + Decimal('500'))

        self.stdout.write(self.style.SUCCESS('Demo data is ready.'))
