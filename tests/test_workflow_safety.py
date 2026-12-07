"""Synthetic tests; every transport is stubbed and no messages are sent."""
import csv
import tempfile
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from engine import followup_engine, lead_scraper, pipeline, social_manager


class WorkflowSafetyTests(unittest.TestCase):
    def test_followup_builds_single_subject_and_sends_through_stub(self):
        smtp = MagicMock()
        smtp.return_value.__enter__.return_value = smtp
        with patch.object(followup_engine.smtplib, 'SMTP', smtp):
            ok = followup_engine.send_followup_email('sender@example.invalid', 'secret',
                'person@example.invalid', 'Casey', 'Example', 2)
        self.assertTrue(ok)
        message = smtp.sendmail.call_args.args[2]
        self.assertEqual(message.count('\nSubject:'), 1)
        self.assertNotIn('55%', message)

    def test_no_fabricated_fallback_leads_on_source_failure(self):
        with patch.object(lead_scraper.requests, 'get', side_effect=RuntimeError('offline')):
            self.assertEqual(lead_scraper.scrape_yc_companies(), [])

    def test_model_configuration_uses_requested_model(self):
        lead = {'First Name': 'Casey', 'Last Name': 'Example', 'Job Title': 'Engineer', 'Company': 'Example'}
        response = MagicMock()
        response.content = [MagicMock(text='Hello')]
        client = MagicMock()
        client.messages.create.return_value = response
        with patch.dict('os.environ', {'ANTHROPIC_MODEL': 'configured-model'}):
            self.assertEqual(pipeline.call_claude_with_retry(client, lead), 'Hello')
        self.assertEqual(client.messages.create.call_args.kwargs['model'], 'configured-model')

    def test_hunter_error_does_not_log_secrets(self):
        with patch.object(lead_scraper, 'HUNTER_KEY', 'secret-sentinel'), \
             patch.object(lead_scraper.requests, 'get', side_effect=RuntimeError('secret-sentinel')), \
             patch.object(lead_scraper.log, 'warning') as warning:
            self.assertIsNone(lead_scraper.find_email_hunter('A', 'B', 'example.invalid'))
            self.assertNotIn('secret-sentinel', str(warning.call_args))

    def test_social_dry_run_does_not_change_calendar(self):
        with tempfile.TemporaryDirectory() as tmp:
            calendar = Path(tmp) / 'calendar.csv'
            calendar.write_text('Date,Time,Platform,Post Content,Status,Post ID\n'
                f'{datetime.now():%Y-%m-%d},00:00,linkedin,Hello,Scheduled,\n')
            before = calendar.read_bytes()
            with patch.object(social_manager, 'CALENDAR_FILE', calendar), \
                 patch.object(social_manager.requests, 'post', side_effect=AssertionError('network')), \
                 patch.object(social_manager.time, 'sleep'):
                social_manager.publish_todays_posts(dry_run=True)
            self.assertEqual(calendar.read_bytes(), before)

    def test_linkedin_success_header_does_not_require_json(self):
        response = MagicMock()
        response.headers = {'x-restli-id': 'urn:test'}
        response.json.side_effect = ValueError('no body')
        with patch.object(social_manager, 'LINKEDIN_TOKEN', 'test'), \
             patch.object(social_manager, 'LINKEDIN_ORG_ID', '1'), \
             patch.object(social_manager.requests, 'post', return_value=response):
            self.assertEqual(social_manager.post_to_linkedin('hello'), 'urn:test')
            response.json.assert_not_called()

    def test_direct_social_dry_run_rejects_generation_without_calls(self):
        for action in ('--generate', '--clutch', '--schedule'):
            with self.subTest(action=action), patch.object(sys, 'argv', ['social_manager.py', '--dry-run', action]), \
                 patch.object(social_manager.anthropic, 'Anthropic', side_effect=AssertionError('provider called')), \
                 self.assertRaises(SystemExit) as result:
                social_manager.main()
            self.assertNotEqual(result.exception.code, 0)

    def test_same_day_future_time_does_not_post(self):
        class Morning(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 7, 9, 0)
        with tempfile.TemporaryDirectory() as tmp:
            calendar = Path(tmp) / 'calendar.csv'
            calendar.write_text('Date,Time,Platform,Post Content,Status,Post ID\n'
                                '2026-12-07,17:00,linkedin,Hello,Scheduled,\n')
            with patch.object(social_manager, 'CALENDAR_FILE', calendar), \
                 patch.object(social_manager, 'datetime', Morning), \
                 patch.object(social_manager, 'post_to_linkedin') as post:
                social_manager.publish_todays_posts()
            post.assert_not_called()

    def test_future_scheduled_post_is_not_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            calendar = Path(tmp) / 'calendar.csv'
            future = datetime.now() + timedelta(days=1)
            calendar.write_text('Date,Time,Platform,Post Content,Status,Post ID\n'
                f'{future:%Y-%m-%d},00:00,linkedin,Hello,Scheduled,\n')
            with patch.object(social_manager, 'CALENDAR_FILE', calendar), \
                 patch.object(social_manager, 'post_to_linkedin') as post:
                social_manager.publish_todays_posts()
            post.assert_not_called()
