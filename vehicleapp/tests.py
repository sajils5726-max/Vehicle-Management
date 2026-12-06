from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Profile, Service


class MechanicFlowSmokeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('test_customer', password='Test@123')
        Profile.objects.filter(user=cls.customer).update(role='customer')
        Service.objects.create(name='Test Service', category='General', estimated_cost=100, estimated_duration_hours=1)

    def test_homepage_renders(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'MechanicFlow')

    def test_login_and_customer_dashboard(self):
        self.assertTrue(self.client.login(username='test_customer', password='Test@123'))
        response = self.client.get(reverse('dashboard'))
        self.assertRedirects(response, reverse('customer_dashboard'))
        response = self.client.get(reverse('customer_dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_database_profile_is_created(self):
        self.assertTrue(Profile.objects.filter(user=self.customer).exists())

    def test_logout_uses_post(self):
        self.client.force_login(self.customer)
        response = self.client.post('/logout/')
        self.assertRedirects(response, '/')
        get_response = self.client.get('/logout/')
        self.assertEqual(get_response.status_code, 405)

    def test_repair_update_endpoints(self):
        from datetime import date, time
        from decimal import Decimal
        from .models import Booking, Vehicle

        mechanic = User.objects.create_user('test_mechanic', password='Test@123')
        Profile.objects.filter(user=mechanic).update(role='mechanic')
        service = Service.objects.first()
        vehicle = Vehicle.objects.create(
            user=self.customer,
            vehicle_type='Car',
            brand='Honda',
            model='Civic',
            registration_number='DL01AB1234',
            fuel_type='Petrol',
            manufacturing_year=2022
        )
        booking = Booking.objects.create(
            customer=self.customer,
            vehicle=vehicle,
            service=service,
            mechanic=mechanic,
            preferred_date=date.today(),
            preferred_time=time(10, 0),
            status='Under Service'
        )

        self.client.force_login(mechanic)
        # Test exact path user encountered: /booking/<pk>/repair-update/
        response = self.client.post(f'/booking/{booking.pk}/repair-update/', {
            'service_charges': '100.00',
            'labor_charges': '500.00',
            'additional_charges': '250.00',
            'repair_notes': 'Brakes replaced and fluid flushed.',
            'completed_work_details': 'New brake pads installed.'
        })
        self.assertEqual(response.status_code, 302)

        booking.refresh_from_db()
        self.assertEqual(booking.status, 'Repair Completed')
        self.assertEqual(booking.repair_notes, 'Brakes replaced and fluid flushed.')
        self.assertEqual(booking.completed_work_details, 'New brake pads installed.')
        self.assertEqual(booking.payment.total_amount, Decimal('850.00'))

        # Also test canonical route: /bookings/<pk>/repair-update/
        response_canonical = self.client.post(f'/bookings/{booking.pk}/repair-update/', {
            'service_charges': '100.00',
            'labor_charges': '600.00',
            'additional_charges': '0.00',
            'repair_notes': 'Final check done.',
            'completed_work_details': 'Tested on road.'
        })
        self.assertEqual(response_canonical.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.payment.total_amount, Decimal('700.00'))

