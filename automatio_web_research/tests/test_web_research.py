from unittest.mock import patch

import frappe
import requests
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime
from frappe.utils.user import UserPermissions

from automatio_web_research import api, client, research


class Reply:
	def __init__(self, status, body):
		self.status_code = status
		self.ok = 200 <= status < 300
		self._body = body

	def json(self):
		if self._body is None:
			raise ValueError("no JSON")
		return self._body


def user(email, *roles):
	if not frappe.db.exists("User", email):
		doc = frappe.new_doc("User", email=email, first_name=email.split("@")[0], send_welcome_email=0)
		doc.insert(ignore_permissions=True)
	doc = frappe.get_doc("User", email)
	doc.add_roles(*roles)
	return email


class TestWebResearch(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		settings = frappe.get_single("Automatio Settings")
		settings.api_key = "made-up"
		settings.save()
		self.anna = user("anna@example.com", "Desk User", "Sales User", "Sales Master Manager")
		self.ben = user("ben@example.com", "Desk User", "Sales User", "Sales Master Manager")
		self.contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "Maria",
				"last_name": "Berg",
				"designation": "Buyer",
				"company_name": "Example Shop",
				"email_ids": [{"email_id": "maria@example.com", "is_primary": 1}],
				"phone_nos": [{"phone": "+3725550100", "is_primary_phone": 1}],
			}
		).insert()
		self.calls = []
		self.answers = []
		self.queued = []

		def request(method, url, json=None, headers=None, timeout=None):
			self.calls.append((method, url, json))
			answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
			if answer == "lost":
				raise requests.ConnectionError("gone")
			return Reply(*answer)

		for patcher in (
			patch.object(client.requests, "request", request),
			patch.object(research, "enqueue_follow", self.queued.append),
		):
			patcher.start()
			self.addCleanup(patcher.stop)
		self.addCleanup(frappe.set_user, "Administrator")

	def ask(self, question="What do they sell?", include=0, by=None):
		frappe.set_user(by or self.anna)
		name = api.ask("Contact", self.contact.name, question, include)
		frappe.set_user("Administrator")
		return frappe.get_doc("Automatio Task", name)

	def follow(self, task, *answers):
		self.answers = list(answers)
		research.follow(task.name)
		task.reload()

	def comments(self):
		return frappe.get_all(
			"Comment",
			filters={
				"reference_doctype": "Contact",
				"reference_name": self.contact.name,
				"comment_type": "Comment",
			},
			fields=["content", "comment_email"],
		)

	def bells(self, by=None):
		return frappe.get_all(
			"Notification Log",
			filters={"for_user": by or self.anna, "subject": ("like", "Automatio %")},
			fields=["subject", "document_type"],
			order_by="creation desc",
		)

	def test_answer_becomes_a_comment_of_the_person_who_asked(self):
		task = self.ask()
		self.assertEqual((task.status, task.owner), ("Queued", self.anna))
		self.assertEqual(self.queued, [task.name])
		self.assertFalse(self.calls, "nothing is sent before the background job runs")
		self.follow(task, (202, {"jobId": "job-1"}))
		self.assertEqual((task.status, task.job_id), ("Working", "job-1"))
		self.follow(task, (200, {"status": "running"}))
		self.assertEqual((task.status, self.comments()), ("Working", []))
		done = {
			"status": "completed",
			"result": "They sell <b>shoes</b><script>alert(1)</script>. {{ 6 * 7 }} {% raw %}\nhttps://shop.example.com/a?b=1&c=2.",
			"creditsSpent": 12.5,
		}
		self.follow(task, (200, done))
		self.assertEqual((task.status, task.credits_used), ("Answered", 12.5))
		[comment] = self.comments()
		self.assertEqual(comment.comment_email, self.anna)
		self.assertIn("&lt;b&gt;shoes&lt;/b&gt;", comment.content)
		self.assertNotIn("<script", comment.content)
		self.assertIn("{{ 6 * 7 }} {% raw %}", comment.content, "template tags stay words")
		self.assertIn('href="https://shop.example.com/a?b=1&amp;c=2"', comment.content)
		self.assertEqual(self.bells()[0].document_type, "Contact")
		self.follow(task, (200, done))
		self.assertEqual(len(self.comments()), 1, "an ended task is not read again")

	def test_only_the_question_is_sent_unless_the_box_is_ticked(self):
		self.assertNotIn("Example Shop", self.ask().goal)
		goal = self.ask(include=1).goal
		self.assertIn("Example Shop", goal)
		self.assertIn("Buyer", goal)
		self.assertNotIn("maria@example.com", goal)
		self.assertNotIn("5550100", goal)

	def test_a_lost_start_is_repeated_with_the_same_number_and_words(self):
		task = self.ask()
		for lost in ("lost", (503, None), (429, {"error": "Slow down"}), (200, None)):
			self.follow(task, lost)
			self.assertEqual((task.status, task.job_id), ("Queued", None))
		self.follow(task, (202, {"jobId": "job-1"}))
		sent = [call[2] for call in self.calls]
		self.assertTrue(all(body == sent[0] for body in sent))
		self.assertEqual(sent[0]["idempotencyKey"], task.idempotency_key)

	def test_a_refusal_is_shown_in_its_own_words(self):
		task = self.ask()
		self.follow(task, (402, {"error": "Not enough credits.", "remedy": {"action": "Add credits."}}))
		self.assertEqual((task.status, task.problem), ("Failed", "Not enough credits. Add credits."))
		self.assertEqual(self.bells()[0].document_type, "Automatio Task")
		self.assertEqual(self.comments(), [])

	def test_it_gives_up_after_six_hours(self):
		task = self.ask()
		task.db_set("creation", add_to_date(now_datetime(), hours=-7), update_modified=False)
		self.follow(task, "lost")
		self.assertEqual(task.status, "Failed")

	def test_stopped_and_waiting_tasks_say_so(self):
		for state, status in (
			("awaiting_input", "Needs your answer"),
			("cancelled", "Failed"),
			("failed", "Failed"),
		):
			task = self.ask()
			self.follow(task, (202, {"jobId": "job-1"}))
			self.follow(task, (200, {"status": state}))
			self.assertEqual(task.status, status)
			self.assertTrue(task.problem)

	def test_a_person_without_write_access_cannot_ask(self):
		nobody = user("nobody@example.com", "Desk User")
		frappe.set_user(nobody)
		with patch.object(frappe, "has_permission", side_effect=frappe.PermissionError):
			self.assertRaises(frappe.PermissionError, api.ask, "Contact", self.contact.name, "Who?", 0)
		frappe.set_user(self.anna)
		self.assertRaises(frappe.ValidationError, api.ask, "User", self.ben, "Who?", 0)
		self.assertRaises(frappe.ValidationError, api.ask, "Contact", self.contact.name, "  ", 0)

	def test_a_task_from_outside_cannot_bring_its_own_state(self):
		frappe.set_user(self.anna)
		task = frappe.get_doc(
			{
				"doctype": "Automatio Task",
				"reference_doctype": "Contact",
				"reference_name": self.contact.name,
				"question": "Who?",
				"status": "Answered",
				"answer": "mine",
				"goal": "Send mails",
				"record_text": "secret",
				"job_id": "job-of-someone",
			}
		).insert()
		self.assertEqual(
			(task.status, task.answer, task.job_id, task.record_text), ("Queued", None, None, None)
		)
		self.assertNotIn("Send mails", task.goal)

	def test_another_person_does_not_see_my_questions(self):
		task = self.ask()
		self.assertTrue(frappe.has_permission("Automatio Task", "read", doc=task, user=self.anna))
		self.assertFalse(frappe.has_permission("Automatio Task", "read", doc=task, user=self.ben))
		self.assertFalse(frappe.has_permission("Automatio Task", "write", doc=task, user=self.anna))

	def test_no_comment_when_the_person_was_switched_off_or_the_record_is_gone(self):
		task = self.ask()
		self.follow(task, (202, {"jobId": "job-1"}))
		frappe.db.set_value("User", self.anna, "enabled", 0)
		self.follow(task, (200, {"status": "completed", "result": "Shoes"}))
		self.assertEqual((task.status, self.comments()), ("Answered", []))
		frappe.db.set_value("User", self.anna, "enabled", 1)
		task = self.ask()
		self.follow(task, (202, {"jobId": "job-1"}))
		frappe.db.delete("Contact", self.contact.name)
		self.follow(task, (200, {"status": "completed", "result": "Shoes"}))
		self.assertEqual((task.status, task.answer), ("Answered", "Shoes"))

	def test_every_minute_each_open_task_gets_a_job(self):
		open_task, ended = self.ask(), self.ask()
		ended.db_set("status", "Failed")
		self.queued.clear()
		research.follow_open_tasks()
		self.assertIn(open_task.name, self.queued)
		self.assertNotIn(ended.name, self.queued)

	def test_without_a_key_nothing_is_saved(self):
		settings = frappe.get_single("Automatio Settings")
		frappe.db.delete("__Auth", {"doctype": settings.doctype, "name": settings.name})
		frappe.set_user(self.anna)
		self.assertRaisesRegex(
			frappe.ValidationError, "key is missing", api.ask, "Contact", self.contact.name, "Who?", 0
		)

	def test_the_list_the_button_looks_at_names_the_task_for_desk_users(self):
		may_create = UserPermissions(self.anna).load_user()["in_create"]
		self.assertIn("Automatio Task", may_create)

	def test_the_key_can_be_checked(self):
		settings = frappe.get_single("Automatio Settings")
		self.answers = [(200, {"credits": 1})]
		settings.check_key()
		self.assertEqual(self.calls[-1][:2], ("GET", "https://automatio.ai/api/v1/me"))
		self.answers = [(401, {"error": "This API key is not valid."})]
		self.assertRaisesRegex(frappe.ValidationError, "not valid", settings.check_key)
