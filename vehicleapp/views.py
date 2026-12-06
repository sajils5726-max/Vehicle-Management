from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import wraps
import uuid

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Booking, Notification, Payment, Profile, ScheduleBlock, Service, Vehicle


def get_profile(user):
    profile, _ = Profile.objects.get_or_create(user=user, defaults={'role': 'admin' if user.is_superuser else 'customer'})
    if user.is_superuser and profile.role != 'admin':
        profile.role = 'admin'
        profile.save(update_fields=['role'])
    return profile


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped(request, *args, **kwargs):
            profile = get_profile(request.user)
            if profile.role not in roles and not request.user.is_superuser:
                return HttpResponseForbidden('You do not have permission to access this page.')
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator


def ensure_payment(booking):
    payment, created = Payment.objects.get_or_create(
        booking=booking,
        defaults={
            'customer': booking.customer,
            'service_charges': booking.service.estimated_cost,
            'labor_charges': Decimal('0'),
            'additional_charges': Decimal('0'),
        },
    )
    if created:
        payment.recalculate()
        payment.save()
    return payment


def home(request):
    return render(request, 'home.html', {'services': Service.objects.filter(is_active=True).order_by('name')})


def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        role = request.POST.get('role', 'customer')
        if not username or not password:
            messages.error(request, 'Username and password are required.')
        elif password != confirm_password:
            messages.error(request, 'Passwords do not match.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'That username is already in use.')
        else:
            user = User.objects.create_user(username=username, email=email, password=password,
                                            first_name=request.POST.get('first_name', '').strip(),
                                            last_name=request.POST.get('last_name', '').strip())
            profile = get_profile(user)
            profile.role = role if role in {'customer', 'mechanic'} else 'customer'
            profile.phone_number = request.POST.get('phone_number', '').strip()
            profile.address = request.POST.get('address', '').strip()
            profile.specialization = request.POST.get('specialization', '').strip()
            profile.experience_years = int(request.POST.get('experience_years') or 0)
            profile.save()
            login(request, user)
            messages.success(request, 'Your account has been created successfully.')
            return redirect('dashboard')
    return render(request, 'auth/register.html')


@login_required
def dashboard(request):
    role = get_profile(request.user).role
    if role == 'admin' or request.user.is_superuser:
        return redirect('admin_dashboard')
    if role == 'mechanic':
        return redirect('mechanic_dashboard')
    return redirect('customer_dashboard')


@login_required
def customer_dashboard(request):
    bookings = Booking.objects.filter(customer=request.user).select_related('vehicle', 'service', 'mechanic').order_by('-created_at')
    return render(request, 'customer/dashboard.html', {
        'profile': get_profile(request.user),
        'vehicles': request.user.vehicles.all().order_by('-id'),
        'bookings': bookings[:8],
        'notifications': request.user.notifications.all()[:8],
    })


@role_required('mechanic')
def mechanic_dashboard(request):
    profile = get_profile(request.user)
    assigned_jobs = Booking.objects.filter(mechanic=request.user).exclude(status__in=['Completed', 'Cancelled', 'Rejected']).select_related('customer', 'vehicle', 'service').order_by('preferred_date', 'preferred_time')
    completed_jobs = Booking.objects.filter(mechanic=request.user, status__in=['Completed', 'Cancelled']).select_related('customer', 'vehicle', 'service').order_by('-updated_at')[:20]
    for booking in list(assigned_jobs) + list(completed_jobs):
        ensure_payment(booking)
    today = timezone.localdate()
    return render(request, 'mechanic/dashboard.html', {
        'profile': profile,
        'stats': {'assigned': assigned_jobs.count(), 'completed': completed_jobs.count(), 'today': assigned_jobs.filter(preferred_date=today).count()},
        'assigned_jobs': assigned_jobs,
        'completed_jobs': completed_jobs,
        'schedule': profile.user.schedule_blocks.all(),
    })


@role_required('admin')
def admin_dashboard(request):
    payments_total = Payment.objects.filter(status='Paid').aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
    return render(request, 'admin/dashboard.html', {
        'stats': {
            'total_customers': Profile.objects.filter(role='customer').count(),
            'total_mechanics': Profile.objects.filter(role='mechanic').count(),
            'total_bookings': Booking.objects.count(),
            'total_revenue': payments_total,
        },
        'recent_bookings': Booking.objects.select_related('customer', 'vehicle', 'service').order_by('-created_at')[:10],
    })


@login_required
def profile_view(request):
    profile = get_profile(request.user)
    if request.method == 'POST':
        request.user.email = request.POST.get('email', '').strip()
        request.user.first_name = request.POST.get('first_name', '').strip()
        request.user.last_name = request.POST.get('last_name', '').strip()
        request.user.save(update_fields=['email', 'first_name', 'last_name'])
        profile.phone_number = request.POST.get('phone_number', '').strip()
        profile.address = request.POST.get('address', '').strip()
        profile.specialization = request.POST.get('specialization', '').strip()
        profile.experience_years = int(request.POST.get('experience_years') or 0)
        profile.working_hours_start = request.POST.get('working_hours_start') or None
        profile.working_hours_end = request.POST.get('working_hours_end') or None
        profile.is_available = request.POST.get('is_available') == 'on'
        profile.save()
        messages.success(request, 'Your profile has been updated.')
        return redirect('profile')
    return render(request, 'profile.html', {'profile': profile})


@role_required('customer')
def vehicles(request):
    return render(request, 'customer/vehicles.html', {'vehicles': request.user.vehicles.all().order_by('-id')})


@role_required('customer')
def vehicle_add(request):
    if request.method == 'POST':
        Vehicle.objects.create(user=request.user, registration_number=request.POST.get('registration_number', '').strip(),
                               vehicle_type=request.POST.get('vehicle_type', 'Car'), brand=request.POST.get('brand', '').strip(),
                               model=request.POST.get('model', '').strip(), manufacturing_year=int(request.POST.get('manufacturing_year') or 2020),
                               fuel_type=request.POST.get('fuel_type', 'Petrol'), description=request.POST.get('description', '').strip())
        messages.success(request, 'Vehicle added successfully.')
    return redirect('vehicles')


@role_required('customer')
def vehicle_edit(request, pk):
    vehicle = get_object_or_404(Vehicle, pk=pk, user=request.user)
    if request.method == 'POST':
        for field in ('registration_number', 'vehicle_type', 'brand', 'model', 'fuel_type', 'description'):
            setattr(vehicle, field, request.POST.get(field, '').strip())
        vehicle.manufacturing_year = int(request.POST.get('manufacturing_year') or vehicle.manufacturing_year)
        vehicle.save()
        messages.success(request, 'Vehicle updated successfully.')
    return redirect('vehicles')


@role_required('customer')
def vehicle_delete(request, pk):
    vehicle = get_object_or_404(Vehicle, pk=pk, user=request.user)
    vehicle.delete()
    messages.success(request, 'Vehicle removed.')
    return redirect('vehicles')


@role_required('customer')
def booking_create(request):
    if request.method == 'POST':
        vehicle = get_object_or_404(Vehicle, pk=request.POST.get('vehicle'), user=request.user)
        service = get_object_or_404(Service, pk=request.POST.get('service'), is_active=True)
        mechanic_id = request.POST.get('mechanic') or None
        mechanic = User.objects.filter(pk=mechanic_id, profile__role='mechanic', profile__is_available=True).first() if mechanic_id else None
        booking = Booking.objects.create(customer=request.user, vehicle=vehicle, service=service, mechanic=mechanic,
                                         preferred_date=request.POST.get('preferred_date'), preferred_time=request.POST.get('preferred_time'),
                                         problem_description=request.POST.get('problem_description', '').strip())
        ensure_payment(booking)
        if mechanic:
            Notification.objects.create(user=mechanic, message=f'New booking {booking.booking_id} has been assigned to you.')
        messages.success(request, f'Booking {booking.booking_id} created successfully.')
        return redirect('booking_detail', booking.pk)
    return render(request, 'customer/booking_create.html', {
        'vehicles': request.user.vehicles.all(),
        'services': Service.objects.filter(is_active=True),
        'mechanics': Profile.objects.filter(role='mechanic', is_available=True).select_related('user'),
        'tomorrow': date.today() + timedelta(days=1),
    })


@login_required
def bookings(request):
    role = get_profile(request.user).role
    qs = Booking.objects.select_related('customer', 'vehicle', 'service', 'mechanic').order_by('-created_at')
    if role == 'customer':
        qs = qs.filter(customer=request.user)
    elif role == 'mechanic':
        qs = qs.filter(mechanic=request.user)
    return render(request, 'booking/history.html', {'bookings': qs})


def _booking_visible_to(user, booking):
    role = get_profile(user).role
    return user.is_superuser or role == 'admin' or booking.customer_id == user.id or booking.mechanic_id == user.id


@login_required
def booking_detail(request, pk):
    booking = get_object_or_404(Booking.objects.select_related('customer', 'vehicle', 'service', 'mechanic'), pk=pk)
    if not _booking_visible_to(request.user, booking):
        return HttpResponseForbidden('You do not have permission to view this booking.')
    ensure_payment(booking)
    payment = Payment.objects.get(booking=booking)
    states = ['Pending', 'Accepted', 'Vehicle Received', 'Under Service', 'Repair Completed', 'Ready for Delivery', 'Completed']
    current_index = states.index(booking.status) if booking.status in states else -1
    return render(request, 'booking/detail.html', {'booking': booking, 'payment': payment, 'current_index': current_index})


@login_required
def booking_cancel(request, pk):
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    if booking.status in {'Pending', 'Accepted'}:
        booking.status = 'Cancelled'
        booking.save(update_fields=['status', 'updated_at'])
        messages.success(request, 'Booking cancelled.')
    return redirect('booking_detail', pk)


@role_required('mechanic', 'admin')
def booking_accept(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    booking.mechanic = request.user if get_profile(request.user).role == 'mechanic' else booking.mechanic
    booking.status = 'Accepted'
    booking.save()
    Notification.objects.create(user=booking.customer, message=f'Booking {booking.booking_id} has been accepted.')
    return redirect('booking_detail', pk)


@role_required('mechanic', 'admin')
def booking_reject(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    booking.status = 'Rejected'
    booking.save(update_fields=['status', 'updated_at'])
    return redirect('bookings')


@role_required('mechanic', 'admin')
def booking_status_update(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if request.method == 'POST':
        status = request.POST.get('status')
        if status in dict(Booking.STATUS_CHOICES):
            booking.status = status
            booking.repair_notes = request.POST.get('repair_notes', booking.repair_notes)
            booking.completed_work_details = request.POST.get('completed_work_details', booking.completed_work_details)
            booking.save()
            ensure_payment(booking)
            Notification.objects.create(user=booking.customer, message=f'Booking {booking.booking_id} is now {status}.')
            messages.success(request, 'Booking status updated.')
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url:
        return redirect(next_url)
    return redirect('booking_detail', pk)


@role_required('mechanic', 'admin')
def booking_repair_update(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if request.method == 'POST':
        repair_notes = request.POST.get('repair_notes', '').strip()
        completed_work_details = request.POST.get('completed_work_details', '').strip()
        service_charges = request.POST.get('service_charges')
        labor_charges = request.POST.get('labor_charges', '0')
        additional_charges = request.POST.get('additional_charges', '0')

        if repair_notes:
            booking.repair_notes = repair_notes
        if completed_work_details:
            booking.completed_work_details = completed_work_details
        booking.status = 'Repair Completed'
        booking.save()

        payment = ensure_payment(booking)
        try:
            if service_charges:
                payment.service_charges = Decimal(str(service_charges))
            if labor_charges:
                payment.labor_charges = Decimal(str(labor_charges))
            if additional_charges:
                payment.additional_charges = Decimal(str(additional_charges))
        except (ValueError, TypeError, ArithmeticError):
            pass
        payment.recalculate()
        payment.save()

        Notification.objects.create(
            user=booking.customer,
            message=f'Repair completed for booking {booking.booking_id}. Total bill: ₹{payment.total_amount}.'
        )
        messages.success(request, f'Repair details and invoice generated for {booking.booking_id}.')

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url:
        return redirect(next_url)
    if request.user.profile.role == 'mechanic':
        return redirect('mechanic_dashboard')
    return redirect('booking_detail', pk=pk)



@login_required
def notifications_read_all(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect('dashboard')


@role_required('admin')
def admin_customers(request):
    return render(request, 'admin/customers.html', {'customers': Profile.objects.filter(role='customer').select_related('user')})


@role_required('admin')
def admin_mechanics(request):
    return render(request, 'admin/mechanics.html', {'mechanics': Profile.objects.filter(role='mechanic').select_related('user')})


@role_required('admin')
def mechanic_add(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        if not username or User.objects.filter(username=username).exists():
            messages.error(request, 'Choose a unique username.')
        else:
            user = User.objects.create_user(username=username, email=request.POST.get('email', '').strip(), password=request.POST.get('password') or 'Mechanic@123')
            user.first_name = request.POST.get('first_name', '').strip()
            user.last_name = request.POST.get('last_name', '').strip()
            user.save()
            profile = get_profile(user)
            profile.role = 'mechanic'
            profile.phone_number = request.POST.get('phone_number', '')
            profile.specialization = request.POST.get('specialization', '')
            profile.experience_years = int(request.POST.get('experience_years') or 0)
            profile.save()
            messages.success(request, 'Mechanic added successfully.')
    return redirect('admin_mechanics')


@role_required('admin')
def admin_services(request):
    return render(request, 'admin/services.html', {'services': Service.objects.order_by('name')})


@role_required('admin')
def service_add(request):
    if request.method == 'POST':
        Service.objects.create(name=request.POST.get('name', '').strip(), category=request.POST.get('category', 'General'),
                               estimated_cost=Decimal(request.POST.get('estimated_cost') or 0), estimated_duration_hours=Decimal(request.POST.get('estimated_duration_hours') or 1),
                               description=request.POST.get('description', '').strip())
        messages.success(request, 'Service package added.')
    return redirect('admin_services')


@role_required('admin')
def service_edit(request, pk):
    service = get_object_or_404(Service, pk=pk)
    if request.method == 'POST':
        service.name = request.POST.get('name', '').strip()
        service.category = request.POST.get('category', 'General')
        service.estimated_cost = Decimal(request.POST.get('estimated_cost') or 0)
        service.estimated_duration_hours = Decimal(request.POST.get('estimated_duration_hours') or 1)
        service.description = request.POST.get('description', '').strip()
        service.save()
        messages.success(request, 'Service package updated.')
    return redirect('admin_services')


@role_required('admin')
def service_delete(request, pk):
    service = get_object_or_404(Service, pk=pk)
    service.is_active = False
    service.save(update_fields=['is_active'])
    messages.success(request, 'Service package archived.')
    return redirect('admin_services')


@role_required('mechanic')
def mechanic_schedule(request):
    if request.method == 'POST':
        unavailable_date = request.POST.get('unavailable_date')
        reason = request.POST.get('reason', '').strip()
        if unavailable_date:
            ScheduleBlock.objects.update_or_create(mechanic=request.user, unavailable_date=unavailable_date, defaults={'reason': reason})
            messages.success(request, 'Unavailable date saved.')
    return redirect('dashboard')


@role_required('mechanic')
def mechanic_schedule_delete(request, pk):
    ScheduleBlock.objects.filter(pk=pk, mechanic=request.user).delete()
    return redirect('dashboard')


@role_required('admin')
def admin_reports(request):
    report_type = request.GET.get('report_type', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    bookings_qs = Booking.objects.select_related('customer', 'vehicle', 'service', 'mechanic').order_by('-created_at')
    payments_qs = Payment.objects.select_related('booking', 'customer').order_by('-payment_date', '-id')
    if start_date:
        bookings_qs = bookings_qs.filter(preferred_date__gte=start_date)
        payments_qs = payments_qs.filter(payment_date__date__gte=start_date)
    if end_date:
        bookings_qs = bookings_qs.filter(preferred_date__lte=end_date)
        payments_qs = payments_qs.filter(payment_date__date__lte=end_date)
    service_report = bookings_qs.values('service__name').annotate(count=Count('id'), total_cost=Sum('payment__total_amount')).order_by('-count')
    return render(request, 'admin/reports.html', {
        'report_type': report_type, 'start_date': start_date, 'end_date': end_date,
        'bookings': bookings_qs, 'payments': payments_qs, 'service_report': service_report,
    })


@login_required
def payment_checkout(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    if booking.customer != request.user and not request.user.is_staff:
        return HttpResponseForbidden('You do not have permission to pay this booking.')
    payment = ensure_payment(booking)
    return render(request, 'payment/checkout.html', {'booking': booking, 'payment': payment})


@login_required
def payment_verify(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id, customer=request.user)
    payment = ensure_payment(booking)
    if request.method == 'POST':
        payment.payment_method = request.POST.get('payment_method', 'UPI')
        payment.status = 'Paid'
        payment.transaction_id = f'TXN-{uuid.uuid4().hex[:12].upper()}'
        payment.payment_date = timezone.now()
        payment.save()
        booking.status = 'Completed' if booking.status == 'Ready for Delivery' else booking.status
        booking.save(update_fields=['status', 'updated_at'])
        messages.success(request, 'Payment completed successfully.')
    return redirect('payment_receipt', booking_id)


@login_required
def payment_receipt(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    if booking.customer != request.user and not request.user.is_staff:
        return HttpResponseForbidden('You do not have permission to view this receipt.')
    return render(request, 'payment/receipt.html', {'booking': booking, 'payment': ensure_payment(booking)})
