from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from waste.models import Category, WasteRequest
from django.core import mail

class WasteRequestTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='General')
        self.user = User.objects.create_user(username='tester', password='pass1234', role='resident')

    def test_create_request_requires_login(self):
        resp = self.client.get(reverse('waste:create_request'))
        self.assertEqual(resp.status_code, 302)  # redirect to login

    def test_create_request_post(self):
        self.client.login(username='tester', password='pass1234')
        resp = self.client.post(reverse('waste:create_request'), {'category': self.cat.id, 'location': '123 Main St', 'details': 'Test pickup'})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(WasteRequest.objects.filter(user=self.user, location='123 Main St').exists())


class WasteModelTests(TestCase):
    def test_create_request(self):
        u = User.objects.create_user(username='wuser', password='pass1234')
        c = Category.objects.create(name='Organic')
        r = WasteRequest.objects.create(user=u, category=c, location='Block A', details='Kitchen waste')
        self.assertEqual(r.user.username, 'wuser')
        self.assertEqual(r.category.name, 'Organic')


class AdminScheduleTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='General')
        self.admin = User.objects.create_user(username='adminu', password='adminpass', role='admin')
        self.user = User.objects.create_user(username='resident1', password='rpass', role='resident', email='res@example.com')
        self.req = WasteRequest.objects.create(user=self.user, category=self.cat, location='X', details='d')

    def test_admin_can_schedule_and_email_sent(self):
        self.client.login(username='adminu', password='adminpass')
        resp = self.client.post(reverse('waste:schedule_request', args=[self.req.id]), {'scheduled_date': '2030-01-01', 'status': 'scheduled'})
        self.assertEqual(resp.status_code, 302)
        r = WasteRequest.objects.get(pk=self.req.pk)
        self.assertEqual(str(r.scheduled_date), '2030-01-01')
        self.assertEqual(r.status, 'scheduled')
        # console backend writes to outbox
        self.assertGreaterEqual(len(mail.outbox), 1)
