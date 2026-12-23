from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.api.progress import compute_xp
from apps.learn.models import Lesson, LessonCompletion, Letter, Word

PASSWORD = 'Kuchli-parol-2026'


class ApiTestCase(APITestCase):
    def setUp(self):
        cache.clear()  # reset throttling between tests

    def register(self, email='ali@example.com'):
        res = self.client.post('/api/v1/auth/register/', {
            'full_name': 'Ali Valiyev', 'email': email, 'password': PASSWORD,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        return res.json()

    def auth(self, email='ali@example.com'):
        data = self.register(email)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + data['tokens']['access'])
        return data


class SeedContentTests(ApiTestCase):
    def test_content_is_seeded(self):
        self.assertEqual(Letter.objects.count(), 28)
        self.assertEqual(Lesson.objects.count(), 17)
        self.assertTrue(Word.objects.exclude(video='').exists())


class AuthTests(ApiTestCase):
    def test_register_returns_user_and_tokens(self):
        data = self.register('Ali@Example.com')
        self.assertEqual(data['user']['email'], 'ali@example.com')
        self.assertEqual(data['user']['first_name'], 'Ali')
        self.assertIn('access', data['tokens'])

    def test_register_rejects_duplicate_and_weak_password(self):
        self.register()
        res = self.client.post('/api/v1/auth/register/', {
            'full_name': 'X', 'email': 'ALI@example.com', 'password': PASSWORD}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('email', res.json())
        res = self.client.post('/api/v1/auth/register/', {
            'full_name': 'X', 'email': 'new@example.com', 'password': '123'}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn("Parol kamida 8", str(res.json()))

    def test_login_refresh_logout(self):
        self.register()
        res = self.client.post('/api/v1/auth/login/', {'email': 'ALI@example.com', 'password': PASSWORD}, format='json')
        self.assertEqual(res.status_code, 200)
        tokens = res.json()['tokens']

        res = self.client.post('/api/v1/auth/login/', {'email': 'ali@example.com', 'password': 'wrong'}, format='json')
        self.assertEqual(res.status_code, 400)

        res = self.client.post('/api/v1/auth/token/refresh/', {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(res.status_code, 200)
        new_refresh = res.json()['refresh']  # rotated

        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + tokens['access'])
        res = self.client.post('/api/v1/auth/logout/', {'refresh': new_refresh}, format='json')
        self.assertEqual(res.status_code, 204)
        res = self.client.post('/api/v1/auth/token/refresh/', {'refresh': new_refresh}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_password_change(self):
        self.auth()
        res = self.client.post('/api/v1/auth/password/change/', {
            'old_password': PASSWORD, 'new_password': 'Yangi-parol-2027'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(User.objects.get().check_password('Yangi-parol-2027'))

    def test_requires_token(self):
        self.assertEqual(self.client.get('/api/v1/me/').status_code, 401)


class ProfileTests(ApiTestCase):
    def test_me_update_and_streak(self):
        self.auth()
        res = self.client.patch('/api/v1/me/', {
            'full_name': 'Vali Aliyev', 'purpose': 'student', 'level': 'basic',
            'daily_goal': 'casual', 'onboarding_completed': True}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        me = res.json()
        self.assertEqual(me['full_name'], 'Vali Aliyev')
        self.assertTrue(me['onboarding_completed'])
        self.assertEqual(me['current_streak'], 1)

        res = self.client.patch('/api/v1/me/', {'purpose': 'hack'}, format='json')
        self.assertEqual(res.status_code, 400)

        streak = self.client.get('/api/v1/me/streak/').json()
        self.assertEqual(len(streak['week']), 7)
        self.assertEqual(streak['freezes_left'], 3)

    def test_onboarding_options_public(self):
        res = self.client.get('/api/v1/onboarding/options/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()['daily_goal']), 3)

    def test_delete_account_requires_password(self):
        self.auth()
        self.assertEqual(self.client.delete('/api/v1/me/', {'password': 'x'}, format='json').status_code, 400)
        self.assertEqual(self.client.delete('/api/v1/me/', {'password': PASSWORD}, format='json').status_code, 204)
        self.assertFalse(User.objects.exists())


class ContentTests(ApiTestCase):
    def test_alphabet(self):
        data = self.client.get('/api/v1/alphabet/').json()
        self.assertEqual(len(data), 28)
        self.assertEqual(data[0]['letter'], 'A')
        self.assertTrue(data[0]['image'].startswith('http://testserver/static/'))
        vowels = self.client.get('/api/v1/alphabet/?type=vowel').json()
        self.assertTrue(all(l['type'] == 'vowel' for l in vowels))

    def test_dictionary(self):
        topics = self.client.get('/api/v1/dictionary/topics/').json()
        self.assertTrue(any(t['slug'] == 'raqamlar' and t['word_count'] == 19 for t in topics))
        words = self.client.get('/api/v1/dictionary/words/?topic=raqamlar').json()
        self.assertEqual(len(words), 19)
        found = self.client.get('/api/v1/dictionary/words/', {'search': 'to‘rt'}).json()
        self.assertEqual([w['word'] for w in found], ["Tört"])
        self.assertIsNotNone(found[0]['video'])
        detail = self.client.get(f"/api/v1/dictionary/words/{found[0]['id']}/").json()
        self.assertEqual(detail['topic'], 'raqamlar')


class CourseTests(ApiTestCase):
    def test_anonymous_course(self):
        data = self.client.get('/api/v1/course/').json()
        self.assertEqual(data['total_lessons'], 17)
        self.assertEqual(data['current_lesson'], '1')
        lessons = data['units'][0]['lessons']
        self.assertEqual([l['status'] for l in lessons[:3]], ['current', 'locked', 'locked'])

    def test_lesson_questions(self):
        data = self.client.get('/api/v1/lessons/1/').json()
        self.assertEqual(data['lesson']['letters'], ['A', 'B'])
        self.assertEqual(len(data['questions']), 4)
        for q in data['questions']:
            self.assertIn(q['answer'], q['options'])
            self.assertEqual(len(q['options']), 4)
        exam = self.client.get('/api/v1/lessons/cp1/').json()
        self.assertEqual(len(exam['questions']), 15)
        self.assertEqual(exam['lesson']['hearts'], 3)

    def test_complete_flow_and_xp(self):
        self.auth()
        # locked lesson cannot be completed
        res = self.client.post('/api/v1/lessons/2/complete/', {'correct': 4, 'total': 4}, format='json')
        self.assertEqual(res.status_code, 403)

        res = self.client.post('/api/v1/lessons/1/complete/', {'correct': 4, 'total': 4}, format='json')
        body = res.json()
        self.assertEqual(res.status_code, 200, body)
        self.assertTrue(body['first_completion'])
        self.assertEqual(body['xp_earned'], 10)
        self.assertEqual(body['total_xp'], 10)
        self.assertEqual(body['next_lesson'], '2')

        # replay: no extra XP, attempts counted
        body = self.client.post('/api/v1/lessons/1/complete/', {'correct': 3, 'total': 4}, format='json').json()
        self.assertEqual(body['xp_earned'], 0)
        self.assertEqual(body['total_xp'], 10)
        self.assertEqual(LessonCompletion.objects.get().attempts, 2)

        progress = self.client.get('/api/v1/me/progress/').json()
        self.assertEqual(progress['completed_lessons'], ['1'])
        self.assertEqual(progress['current_lesson'], '2')
        self.assertEqual(progress['daily']['done'], 1)

    def test_checkpoint_hearts(self):
        self.auth()
        for key in ['1', '2', '3', '4', '5']:
            self.client.post(f'/api/v1/lessons/{key}/complete/', {'correct': 1, 'total': 1}, format='json')
        # Failing is decided by the shared hearts; mistakes only lower the XP
        res = self.client.post('/api/v1/lessons/cp1/complete/',
                               {'correct': 11, 'total': 15, 'mistakes': 4}, format='json').json()
        self.assertTrue(res['passed'])
        self.assertEqual(res['xp_earned'], 10)  # 30 → 20 → 10, never less than a third
        self.assertEqual(compute_xp(Lesson.objects.get(key='cp1'), 1), (True, 20))
        self.assertEqual(compute_xp(Lesson.objects.get(key='cp3'), 2), (True, 30))

    def test_invalid_completion_payload(self):
        self.auth()
        res = self.client.post('/api/v1/lessons/1/complete/', {'correct': 5, 'total': 4}, format='json')
        self.assertEqual(res.status_code, 400)


class ProgressSyncTests(ApiTestCase):
    """The website (session login) and the app (token) share one progress."""
    URL = '/api/v1/me/progress/import/'

    def finish(self, key):
        return self.client.post(f'/api/v1/lessons/{key}/complete/', {'correct': 4, 'total': 4}, format='json').json()

    def test_daily_bonus_once_a_day(self):
        self.auth()
        self.assertEqual([self.finish(k)['daily_bonus'] for k in ['1', '2', '3', '4']], [0, 0, 20, 0])
        progress = self.client.get('/api/v1/me/progress/').json()
        self.assertEqual(progress['total_xp'], 10 + 15 + 15 + 15 + 20)

    def test_import_guest_progress(self):
        self.auth()
        payload = {'completed_lessons': ['1', '2', 'nope'], 'today': ['2'], 'total_xp': 25}
        data = self.client.post(self.URL, payload, format='json').json()
        self.assertEqual(data['completed_lessons'], ['1', '2'])
        self.assertEqual(data['total_xp'], 25)
        self.assertEqual(data['daily']['done'], 1)
        self.assertEqual(data['current_lesson'], '3')
        # Sending it again changes nothing
        self.assertEqual(self.client.post(self.URL, payload, format='json').json()['total_xp'], 25)

    def test_import_limits_xp(self):
        self.auth()
        data = self.client.post(self.URL, {'completed_lessons': ['1', '15'], 'total_xp': 99999}, format='json').json()
        self.assertEqual(data['total_xp'], 20)  # lesson 1 and the removed "Ng" lesson
        for _ in range(2):
            data = self.client.post(self.URL, {'completed_lessons': ['15'], 'total_xp': 99999}, format='json').json()
        self.assertEqual(data['total_xp'], 20)

    def test_import_requires_login(self):
        self.assertEqual(self.client.post(self.URL, {}, format='json').status_code, 401)

    def test_website_shows_account_progress(self):
        self.auth()
        self.finish('1')
        web = self.client_class()
        web.force_login(User.objects.get())
        self.assertContains(web.get('/learn/'), '"total_xp": 10, "completed": ["1"], "daily_done": 1, "daily_target": 3')
        self.assertContains(web.get('/user/profile/'), '1 / 17')
        self.assertRedirects(self.client_class().get('/learn/'), '/user/login/?next=/learn/')


class HeartTests(ApiTestCase):
    def test_hearts_are_lost_and_come_back(self):
        from datetime import timedelta
        from django.utils import timezone

        from apps.api.hearts import MAX_HEARTS, REFILL_EVERY
        from apps.users.models import UserProfile

        self.auth()
        self.assertEqual(self.client.get('/api/v1/me/hearts/').json(), {'count': MAX_HEARTS, 'max': MAX_HEARTS, 'next_in': None})
        for left in range(MAX_HEARTS - 1, -1, -1):
            data = self.client.post('/api/v1/me/hearts/lose/').json()
            self.assertEqual(data['count'], left)
        self.assertEqual(self.client.post('/api/v1/me/hearts/lose/').json()['count'], 0)  # never below zero
        self.assertLessEqual(data['next_in'], REFILL_EVERY.total_seconds())

        # Two refill periods later two hearts are back, and the clock keeps running for the third
        UserProfile.objects.update(hearts_updated_at=timezone.now() - 2 * REFILL_EVERY - timedelta(minutes=5))
        data = self.client.get('/api/v1/me/progress/').json()['hearts']
        self.assertEqual(data['count'], 2)
        self.assertAlmostEqual(data['next_in'], (REFILL_EVERY - timedelta(minutes=5)).total_seconds(), delta=5)

        UserProfile.objects.update(hearts_updated_at=timezone.now() - 10 * REFILL_EVERY)
        self.assertEqual(self.client.get('/api/v1/me/hearts/').json()['count'], MAX_HEARTS)

    def test_hearts_require_login(self):
        self.assertEqual(self.client.post('/api/v1/me/hearts/lose/').status_code, 401)


class SettingsPageTests(ApiTestCase):
    """The website's settings page (session login, plain HTML forms)."""
    def setUp(self):
        super().setUp()
        self.register('ali@example.com')
        self.user = User.objects.get()
        self.web = self.client_class()
        self.web.force_login(self.user)

    def post(self, **data):
        return self.web.post('/user/settings/', data)

    def test_page_shows_real_data(self):
        html = self.web.get('/user/settings/').content.decode()
        self.assertIn('value="ali@example.com"', html)
        self.assertNotIn('Sardorbek', html)

    def test_save_name_and_goal(self):
        res = self.post(form='profile', full_name='  Ali   Valiyev ', email='ali@example.com', daily_goal='serious')
        self.assertRedirects(res, '/user/settings/', fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name), ('Ali', 'Valiyev'))
        self.assertEqual(self.user.profile.daily_goal, 'serious')
        self.assertContains(self.web.get('/learn/'), '"daily_target": 5')

    def test_choose_avatar(self):
        from apps.users.models import UserProfile
        default = self.web.get('/user/profile/').content.decode()
        self.assertIn('img/avatars/', default)  # a picture before anything is chosen
        self.post(form='profile', full_name='Ali', email='ali@example.com', avatar='bobo')
        self.assertEqual(UserProfile.objects.get(user=self.user).avatar, 'bobo')
        self.assertContains(self.web.get('/user/profile/'), 'img/avatars/bobo.svg')
        self.assertContains(self.web.get('/learn/'), 'class="nav-avatar" src="/static/img/avatars/bobo.svg"')
        self.assertNotContains(self.web.get('/learn/'), 'class="nav-status"')  # no status by default
        self.post(form='profile', full_name='Ali', email='ali@example.com', status='coffee')
        self.assertContains(self.web.get('/learn/'), 'class="nav-status" src="/static/img/status/coffee.svg"')
        self.assertContains(self.web.get('/user/profile/'), 'avatar-status')
        self.post(form='profile', full_name='Ali', email='ali@example.com', status='')
        self.assertEqual(UserProfile.objects.get(user=self.user).status, '')
        res = self.post(form='profile', full_name='Ali', email='ali@example.com', avatar='../x')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(UserProfile.objects.get(user=self.user).avatar, 'bobo')

    def test_email_change_needs_password_and_moves_login(self):
        res = self.post(form='profile', full_name='Ali', email='new@example.com', daily_goal='regular')
        self.assertContains(res, 'joriy parolni kiriting')
        self.post(form='profile', full_name='Ali', email='new@example.com', daily_goal='regular', current_password=PASSWORD)
        self.user.refresh_from_db()
        self.assertEqual((self.user.email, self.user.username), ('new@example.com', 'new@example.com'))
        res = self.client.post('/api/v1/auth/login/', {'email': 'new@example.com', 'password': PASSWORD}, format='json')
        self.assertEqual(res.status_code, 200)

    def test_email_must_be_free(self):
        User.objects.create_user(username='taken@example.com', email='taken@example.com', password='x')
        res = self.post(form='profile', full_name='Ali', email='TAKEN@example.com', current_password=PASSWORD)
        self.assertContains(res, 'boşqa akkauntga tegişli')

    def test_password_change_keeps_session(self):
        res = self.post(form='password', current_password='wrong', new_password='Yangi-parol-2027', new_password2='Yangi-parol-2027')
        self.assertContains(res, 'Joriy parol notöğri')
        res = self.post(form='password', current_password=PASSWORD, new_password='Yangi-parol-2027', new_password2='boshqa')
        self.assertContains(res, 'bir xil emas')
        self.post(form='password', current_password=PASSWORD, new_password='Yangi-parol-2027', new_password2='Yangi-parol-2027')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Yangi-parol-2027'))
        self.assertEqual(self.web.get('/user/settings/').status_code, 200)  # still signed in

    def test_account_without_email(self):
        tg = User.objects.create_user(username='tg_42', first_name='Vali')
        tg.set_unusable_password(); tg.save()
        web = self.client_class(); web.force_login(tg)
        web.post('/user/settings/', {'form': 'profile', 'full_name': 'Vali Aliyev', 'email': ''})
        tg.refresh_from_db()
        self.assertEqual(tg.last_name, 'Aliyev')
        res = web.post('/user/settings/', {'form': 'password', 'new_password': 'Yangi-parol-2027', 'new_password2': 'Yangi-parol-2027'})
        self.assertContains(res, 'Avval yuqorida elektron poçtangizni saqlang')
        web.post('/user/settings/', {'form': 'profile', 'full_name': 'Vali', 'email': 'vali@example.com'})
        web.post('/user/settings/', {'form': 'password', 'new_password': 'Yangi-parol-2027', 'new_password2': 'Yangi-parol-2027'})
        res = self.client.post('/api/v1/auth/login/', {'email': 'vali@example.com', 'password': 'Yangi-parol-2027'}, format='json')
        self.assertEqual(res.status_code, 200)

    def test_delete_account(self):
        self.assertContains(self.post(form='delete', password='wrong', confirm='1'), 'Parol notöğri')
        self.assertContains(self.post(form='delete', password=PASSWORD), 'tasdiqlang')
        self.assertRedirects(self.post(form='delete', password=PASSWORD, confirm='1'), '/', fetch_redirect_response=False)
        self.assertFalse(User.objects.exists())


class TranslateTests(ApiTestCase):
    def test_words_and_fingerspelling(self):
        res = self.client.post('/api/v1/translate/', {'text': "Sarimsoq piyoz, uch shaftoli!"}, format='json')
        self.assertEqual(res.status_code, 200)
        segs = res.json()['segments']
        self.assertEqual(segs[0]['type'], 'word')
        self.assertEqual(segs[0]['text'], 'Sarimsoq piyoz')
        self.assertEqual(segs[1]['text'], 'Uç')
        self.assertEqual(segs[2]['type'], 'letters')
        self.assertEqual([l['letter'] for l in segs[2]['letters']], ['Ş', 'A', 'F', 'T', 'O', 'L', 'I'])

    def test_uzbek_apostrophes(self):
        segs = self.client.post('/api/v1/translate/', {'text': "go‘zal g'alaba"}, format='json').json()['segments']
        self.assertEqual([l['letter'] for l in segs[0]['letters']], ['G', 'Ö', 'Z', 'A', 'L'])
        self.assertEqual([l['letter'] for l in segs[1]['letters']], ['Ğ', 'A', 'L', 'A', 'B', 'A'])

    def test_empty_text(self):
        self.assertEqual(self.client.post('/api/v1/translate/', {'text': ''}, format='json').status_code, 400)


class SchemaTests(ApiTestCase):
    def test_openapi_schema_builds(self):
        res = self.client.get('/api/v1/schema/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.client.get('/api/v1/docs/').status_code, 200)


# --------------------------------------------------------------------------
# Social sign-in
# --------------------------------------------------------------------------
import hashlib  # noqa: E402
import hmac  # noqa: E402
import time  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from unittest import mock  # noqa: E402

import jwt  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from django.test import override_settings  # noqa: E402

GOOGLE_CLIENT = 'test-client.apps.googleusercontent.com'
BOT_TOKEN = '123456:TEST-bot-token'
_RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def google_token(sub='g-1', email='gulnora@gmail.com', aud=GOOGLE_CLIENT, verified=True, **extra):
    now = int(time.time())
    claims = {'iss': 'https://accounts.google.com', 'aud': aud, 'sub': sub, 'email': email,
              'email_verified': verified, 'given_name': 'Gulnora', 'family_name': 'Karimova',
              'iat': now, 'exp': now + 600, **extra}
    return jwt.encode(claims, _RSA, algorithm='RS256', headers={'kid': 'test'})


def telegram_payload(tg_id=777, auth_date=None, **fields):
    data = {'id': tg_id, 'first_name': 'Sardor', 'username': 'sardor_uz',
            'auth_date': auth_date or int(time.time()), **fields}
    check = '\n'.join(f'{k}={data[k]}' for k in sorted(data))
    data['hash'] = hmac.new(hashlib.sha256(BOT_TOKEN.encode()).digest(), check.encode(), hashlib.sha256).hexdigest()
    return data


@override_settings(GOOGLE_CLIENT_IDS=[GOOGLE_CLIENT], TELEGRAM_BOT_TOKEN=BOT_TOKEN)
class SocialLoginTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=_RSA.public_key()))
        patcher = mock.patch('apps.api.social._google_jwks', return_value=fake_jwks)
        patcher.start()
        self.addCleanup(patcher.stop)

    # Google ---------------------------------------------------------------
    def test_google_creates_then_reuses_account(self):
        res = self.client.post('/api/v1/auth/google/', {'id_token': google_token()}, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        body = res.json()
        self.assertTrue(body['created'])
        self.assertEqual(body['user']['email'], 'gulnora@gmail.com')
        self.assertEqual(body['user']['providers'], ['google'])
        self.assertFalse(body['user']['has_password'])

        res = self.client.post('/api/v1/auth/google/', {'id_token': google_token()}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()['created'])
        self.assertEqual(User.objects.count(), 1)

    def test_google_links_existing_email_account(self):
        self.register('gulnora@gmail.com')
        res = self.client.post('/api/v1/auth/google/', {'id_token': google_token()}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertTrue(res.json()['user']['has_password'])

    def test_google_rejects_bad_tokens(self):
        for token in [google_token(aud='someone-else'), google_token(verified=False),
                      google_token(exp=int(time.time()) - 10), 'not-a-jwt']:
            res = self.client.post('/api/v1/auth/google/', {'id_token': token}, format='json')
            self.assertEqual(res.status_code, 400, token)
        self.assertFalse(User.objects.exists())

    @override_settings(GOOGLE_CLIENT_IDS=[])
    def test_google_not_configured(self):
        res = self.client.post('/api/v1/auth/google/', {'id_token': google_token()}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('sozlanmagan', res.json()['detail'])

    # Telegram -------------------------------------------------------------
    def test_telegram_creates_then_reuses_account(self):
        res = self.client.post('/api/v1/auth/telegram/', telegram_payload(), format='json')
        self.assertEqual(res.status_code, 201, res.content)
        user = res.json()['user']
        self.assertEqual(user['first_name'], 'Sardor')
        self.assertEqual(user['email'], '')
        self.assertEqual(user['telegram_username'], 'sardor_uz')
        res = self.client.post('/api/v1/auth/telegram/', telegram_payload(), format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_telegram_rejects_forged_or_old_data(self):
        forged = telegram_payload()
        forged['first_name'] = 'Hacker'
        self.assertEqual(self.client.post('/api/v1/auth/telegram/', forged, format='json').status_code, 400)
        old = telegram_payload(auth_date=int(time.time()) - 3 * 86400)
        self.assertEqual(self.client.post('/api/v1/auth/telegram/', old, format='json').status_code, 400)
        self.assertFalse(User.objects.exists())

    # Linking, disconnect, passwordless accounts ---------------------------
    def test_link_telegram_to_signed_in_user_and_disconnect(self):
        self.auth()
        res = self.client.post('/api/v1/auth/telegram/', telegram_payload(), format='json')
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()['user']['providers'], ['telegram'])
        self.assertEqual(User.objects.count(), 1)

        res = self.client.delete('/api/v1/me/social/telegram/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['providers'], [])

    def test_cannot_link_account_owned_by_someone_else(self):
        self.client.post('/api/v1/auth/telegram/', telegram_payload(), format='json')
        self.auth('other@example.com')
        res = self.client.post('/api/v1/auth/telegram/', telegram_payload(), format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('boşqa foydalanuvçiga', res.json()['detail'])

    def test_passwordless_user_rules(self):
        tokens = self.client.post('/api/v1/auth/telegram/', telegram_payload(), format='json').json()['tokens']
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + tokens['access'])
        # the only way to sign in cannot be removed
        self.assertEqual(self.client.delete('/api/v1/me/social/telegram/').status_code, 400)
        # can set a first password without the old one
        res = self.client.post('/api/v1/auth/password/change/', {'new_password': PASSWORD}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + res.json()['access'])
        self.assertTrue(self.client.get('/api/v1/me/').json()['has_password'])

    def test_passwordless_account_delete_needs_confirm(self):
        tokens = self.client.post('/api/v1/auth/google/', {'id_token': google_token()}, format='json').json()['tokens']
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + tokens['access'])
        self.assertEqual(self.client.delete('/api/v1/me/', {}, format='json').status_code, 400)
        self.assertEqual(self.client.delete('/api/v1/me/', {'confirm': True}, format='json').status_code, 204)
        self.assertFalse(User.objects.exists())


@override_settings(GOOGLE_CLIENT_IDS=[GOOGLE_CLIENT], GOOGLE_WEB_CLIENT_ID=GOOGLE_CLIENT,
                   TELEGRAM_BOT_TOKEN=BOT_TOKEN, TELEGRAM_BOT_ID='123456')
class WebSocialLoginTests(SocialLoginTests.__mro__[1]):
    """Buttons on the website login/signup pages (session login, JSON endpoints)."""

    def setUp(self):
        super().setUp()
        fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=_RSA.public_key()))
        patcher = mock.patch('apps.api.social._google_jwks', return_value=fake_jwks)
        patcher.start()
        self.addCleanup(patcher.stop)

    def post_json(self, url, data):
        import json
        return self.client.post(url, json.dumps(data), content_type='application/json')

    def test_buttons_rendered(self):
        html = self.client.get('/user/login/').content.decode()
        self.assertIn('accounts.google.com/gsi/client', html)
        self.assertIn('Telegram orqali kiriş', html)
        session = self.client.session
        session['onboarding'] = {'purpose': 'curiosity', 'level': 'beginner', 'daily_goal': 'regular'}
        session.save()
        self.assertIn("Telegram orqali röyxatdan ötiş", self.client.get('/user/signup/').content.decode())

    def test_google_signup_after_questions_uses_answers(self):
        self.client.post('/user/start/', {'purpose': 'professional', 'level': 'basic', 'daily_goal': 'casual'})
        res = self.post_json('/user/auth/google/', {'credential': google_token()})
        self.assertEqual(res.json()['redirect'], '/learn/')
        from apps.users.models import UserProfile
        profile = UserProfile.objects.get()
        self.assertEqual((profile.purpose, profile.level, profile.daily_goal, profile.onboarding_completed),
                         ('professional', 'basic', 'casual', True))

    def test_google_web_login_new_user_goes_to_welcome(self):
        res = self.post_json('/user/auth/google/', {'credential': google_token()})
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()['redirect'], '/user/welcome/')
        self.assertEqual(self.client.get('/user/profile/').status_code, 200)  # session is logged in

    def test_telegram_web_login_respects_next_after_onboarding(self):
        self.post_json('/user/auth/telegram/', telegram_payload())
        from apps.users.models import UserProfile
        UserProfile.objects.update(onboarding_completed=True)
        self.client.logout()
        res = self.post_json('/user/auth/telegram/', {**telegram_payload(), 'next': '/learn/alphabet/'})
        self.assertEqual(res.json()['redirect'], '/learn/alphabet/')
        res = self.post_json('/user/auth/telegram/', {**telegram_payload(), 'next': 'https://evil.com/'})
        self.assertEqual(res.json()['redirect'], '/learn/')

    def test_web_rejects_bad_data(self):
        self.assertEqual(self.post_json('/user/auth/google/', {'credential': 'x'}).status_code, 400)
        forged = telegram_payload(); forged['id'] = 1
        self.assertEqual(self.post_json('/user/auth/telegram/', forged).status_code, 400)
        self.assertEqual(self.client.get('/user/auth/google/').status_code, 405)

    @override_settings(GOOGLE_WEB_CLIENT_ID='', TELEGRAM_BOT_ID='')
    def test_buttons_hidden_when_not_configured(self):
        html = self.client.get('/user/login/').content.decode()
        self.assertNotIn('gsi/client', html)
        self.assertNotIn('telegramBtn', html)


class OnboardingFlowTests(APITestCase):
    """/learn/ -> login -> questions -> /learn/ as a guest (reminded to sign up) -> signup keeps the answers."""
    ANSWERS = {'purpose': 'deaf_family', 'level': 'beginner', 'daily_goal': 'serious'}

    def test_learn_needs_login(self):
        self.assertRedirects(self.client.get('/learn/'), '/user/login/?next=/learn/')

    def test_login_links_to_questions(self):
        self.assertContains(self.client.get('/user/login/'), 'href="/user/start/"')

    def test_signup_asks_questions_first(self):
        self.assertRedirects(self.client.get('/user/signup/?next=/learn/'), '/user/start/?next=%2Flearn%2F',
                             fetch_redirect_response=False)
        page = self.client.get('/user/start/')
        for text in ('Surdo tilini nima uçun örganmoqçisiz?', 'Surdo tilini qançalik bilasiz?',
                     'Kuniga qança vaqt ajratmoqçisiz?', 'Kunlik maqsad: 5 ta dars'):
            self.assertContains(page, text)

    def test_all_answers_needed(self):
        res = self.client.post('/user/start/', {**self.ANSWERS, 'level': ''})
        self.assertContains(res, 'har bir savolga javob bering')
        self.assertNotIn('onboarding', self.client.session)
        res = self.client.post('/user/start/', {**self.ANSWERS, 'daily_goal': 'forever'})
        self.assertEqual(res.status_code, 200)

    @mock.patch('apps.users.views.verify_turnstile', return_value=True)
    def test_signup_saves_answers_and_daily_goal(self, _):
        res = self.client.post('/user/start/', self.ANSWERS)
        self.assertRedirects(res, '/learn/')
        res = self.client.post('/user/signup/', {'full_name': 'Ali Valiyev', 'email': 'ali@example.com',
                                                 'password': 'Kuchli-parol-2026', 'cf-turnstile-response': 'ok'})
        self.assertRedirects(res, '/learn/')
        profile = User.objects.get(email='ali@example.com').profile
        self.assertEqual((profile.purpose, profile.level, profile.daily_goal, profile.onboarding_completed),
                         ('deaf_family', 'beginner', 'serious', True))
        self.assertContains(self.client.get('/learn/'), '"daily_target": 5')
        self.assertNotIn('onboarding', self.client.session)

    def test_guest_tries_path_after_questions(self):
        self.client.post('/user/start/', self.ANSWERS)
        page = self.client.get('/learn/')
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Progressingiz hali saqlanmagan')
        self.assertContains(page, 'href="/user/signup/"')
        self.assertContains(page, '<meta name="guest-daily-target" content="5">')  # 30+ minutes a day
        self.assertEqual(self.client.get('/user/signup/').status_code, 200)  # questions already answered


class AchievementTests(ApiTestCase):
    """Progress bars instead of locks; the profile shows the three nearest, a page shows all."""

    def setUp(self):
        super().setUp()
        self.auth()
        self.user = User.objects.get()
        self.web = self.client_class()
        self.web.force_login(self.user)

    def finish(self, key):
        self.client.post(f'/api/v1/lessons/{key}/complete/', {'correct': 4, 'total': 4}, format='json')

    def test_progress_and_nearest_three(self):
        from apps.users.achievements import achievements_for, closest
        self.finish('1')
        self.finish('2')
        items = {a['key']: a for a in achievements_for(self.user, self.user.profile)}
        self.assertTrue(items['first_step']['earned'])
        self.assertEqual((items['curious']['value'], items['curious']['goal']), (2, 5))
        self.assertEqual(items['graduate']['goal'], 17)
        self.assertEqual(items['champion']['goal'], 3)
        nearest = [a['key'] for a in closest(list(items.values()))]
        self.assertEqual(len(nearest), 3)
        self.assertNotIn('first_step', nearest)  # already earned
        self.assertEqual(nearest[0], 'curious')  # 40% done

    def test_profile_shows_three_with_bars_and_link(self):
        self.finish('1')
        html = self.web.get('/user/profile/').content.decode()
        self.assertEqual(html.count('class="achievement-item'), 3)
        self.assertIn('achievement-bar', html)
        self.assertNotIn('fa-lock', html)
        self.assertIn('href="/user/achievements/"', html)

    def test_all_achievements_page(self):
        self.finish('1')
        html = self.web.get('/user/achievements/').content.decode()
        self.assertEqual(html.count('class="achievement-item'), 13)
        self.assertEqual(html.count('achievement-item is-earned'), 2)  # first lesson, and with 100%
        self.assertIn('2 / 13 ta yutuq', html)
        self.assertIn('img/achievements/first_step.svg', html)
        self.assertRedirects(self.client_class().get('/user/achievements/'), '/user/login/?next=/user/achievements/')


class AppProfileApiTests(ApiTestCase):
    """The app reads and changes the avatar and status, and lists achievements."""

    def test_avatar_status_and_achievements(self):
        self.auth()
        me = self.client.get('/api/v1/me/').json()
        self.assertIn(me['avatar'], ['aziz', 'malika', 'nodira', 'timur', 'laylo', 'bobur', 'zilola', 'bobo'])
        self.assertEqual(me['status'], '')
        me = self.client.patch('/api/v1/me/', {'avatar': 'bobo', 'status': 'coffee'}, format='json').json()
        self.assertEqual((me['avatar'], me['status']), ('bobo', 'coffee'))
        self.assertEqual(self.client.patch('/api/v1/me/', {'status': ''}, format='json').json()['status'], '')
        self.assertEqual(self.client.patch('/api/v1/me/', {'avatar': 'nobody'}, format='json').status_code, 400)

        self.client.post('/api/v1/lessons/1/complete/', {'correct': 4, 'total': 4}, format='json')
        items = self.client.get('/api/v1/me/achievements/').json()
        self.assertEqual(len(items), 13)
        first = items[0]
        self.assertEqual((first['key'], first['earned'], first['value'], first['goal']), ('first_step', True, 1, 1))
        self.assertTrue(first['image'].endswith('/static/img/achievements/first_step.svg'))
