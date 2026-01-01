from django.test import TestCase
from .models import User
from django.urls import reverse


class UserManagementTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='admin', password='pass1234', role='admin', is_superuser=False)
        self.res = User.objects.create_user(username='res', password='pass1234', role='resident')

    def test_manage_requires_admin(self):
        # anonymous redirected
        resp = self.client.get(reverse('accounts:manage'))
        self.assertEqual(resp.status_code, 302)
        # login as resident -> forbidden
        self.client.login(username='res', password='pass1234')
        resp = self.client.get(reverse('accounts:manage'))
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_manage(self):
        self.client.login(username='admin', password='pass1234')
        resp = self.client.get(reverse('accounts:manage'))
        self.assertEqual(resp.status_code, 200)
        # toggle resident active
        res = User.objects.get(username='res')
        self.assertTrue(res.is_active)
        resp = self.client.get(reverse('accounts:toggle_active', args=[res.id]))
        self.assertEqual(resp.status_code, 302)
        res.refresh_from_db()
        self.assertFalse(res.is_active)


class UserModelTests(TestCase):
    def test_create_user(self):
        u = User.objects.create_user(username='testuser', password='pass1234', role='resident')
        self.assertEqual(u.username, 'testuser')
        self.assertTrue(u.is_resident())
