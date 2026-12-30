"""The background part: starts the tasks, asks how they are, and brings the answers back.

A question is saved, with a number of its own, before anything is sent. A repeated start
carries the same number, so a lost connection does not start or pay a task twice."""

import re

import frappe
from frappe import _
from frappe.utils import add_to_date, escape_html, get_fullname, now_datetime

from automatio_web_research import client

GIVE_UP_AFTER_HOURS = 6
OPEN = ("Queued", "Working")
STATUS_OF = {
	"completed": "Answered",
	"awaiting_input": "Needs your answer",
	"failed": "Failed",
	"cancelled": "Failed",
}
METHOD = "automatio_web_research.research.follow"


def enqueue_follow(name: str) -> None:
	frappe.enqueue(
		METHOD,
		queue="short",
		job_id=f"automatio-task-{name}",
		deduplicate=True,
		enqueue_after_commit=True,
		task_name=name,
	)


def follow_open_tasks() -> None:
	"""Every minute. Each task has a job of its own, so one that breaks does not undo another."""
	for name in frappe.get_all(
		"Automatio Task", filters={"status": ("in", OPEN)}, order_by="creation", limit=200, pluck="name"
	):
		enqueue_follow(name)


def follow(task_name: str) -> None:
	# The lock makes a second worker wait, so an answer is added once.
	task = frappe.get_doc("Automatio Task", task_name, for_update=True)
	if task.status not in OPEN:
		return
	try:
		api_key = get_api_key()
		if task.job_id:
			_take(task, client.read_task(api_key, task.job_id))
		else:
			job_id = client.start_task(api_key, task.goal, task.idempotency_key)
			task.db_set({"job_id": job_id, "status": "Working"})
	except frappe.ValidationError as error:
		_end(task, "Failed", problem=str(error))
	except client.AutomatioError as error:
		too_old = task.creation < add_to_date(now_datetime(), hours=-GIVE_UP_AFTER_HOURS)
		if too_old or not error.unsure:
			_end(task, "Failed", problem=str(error))


def get_api_key() -> str:
	key = frappe.get_single("Automatio Settings").get_password("api_key", raise_exception=False)
	if not key:
		frappe.throw(_("The Automatio API key is missing. A System Manager sets it in Automatio Settings."))
	return key


def _take(task, answer: dict) -> None:
	state = answer.get("status")
	if state not in client.ENDED:
		return
	text = answer.get("result") if isinstance(answer.get("result"), str) else ""
	credits_used = answer.get("creditsSpent")
	problems = {
		"failed": _("The task failed."),
		"cancelled": _("The task was stopped."),
		"awaiting_input": _("The agent needs an answer before it can go on. Open Automatio to give it."),
	}
	_end(
		task,
		STATUS_OF[state],
		answer=text.strip(),
		problem=problems.get(state),
		credits_used=credits_used if isinstance(credits_used, int | float) else 0,
	)


def _end(task, status: str, **values) -> None:
	task.db_set({"status": status, **values})
	if status == "Answered" and task.answer and _add_comment(task):
		_notify(task, _("Automatio answered: {0}"), task.reference_doctype, task.reference_name)
	elif status == "Answered":
		_notify(task, _("Automatio answered: {0}"), task.doctype, task.name)
	else:
		_notify(task, _("Automatio could not answer: {0}"), task.doctype, task.name)


def _add_comment(task) -> bool:
	"""In the name of the person who asked, if they may still write on the record."""
	if not frappe.db.exists(task.reference_doctype, task.reference_name):
		return False
	if not frappe.db.get_value("User", task.owner, "enabled"):
		return False
	record = frappe.get_doc(task.reference_doctype, task.reference_name)
	if not frappe.has_permission(record.doctype, "write", doc=record, user=task.owner):
		return False
	record.add_comment(
		"Comment",
		text=comment_html(task.question, task.answer),
		comment_email=task.owner,
		comment_by=get_fullname(task.owner),
	)
	return True


def comment_html(question: str, answer: str) -> str:
	return "<p><b>{}</b></p><p>{}</p><p><i>{}</i></p>".format(
		_lines(_("Automatio (AI) was asked: {0}").format(question)),
		_lines(answer),
		_("Written by an AI agent. Check it before you use it."),
	)


def _lines(text: str) -> str:
	"""Plain text as safe HTML: everything is escaped, and only http and https addresses become links."""
	html = "<br>".join(escape_html(line) for line in text.splitlines())
	return re.sub(
		r"https?://[^\s<>\"']+[^\s<>\"'.,;:!?)\]]",
		lambda match: f'<a href="{match[0]}" target="_blank" rel="noopener noreferrer nofollow">{match[0]}</a>',
		html,
	)


def _notify(task, subject: str, doctype: str, name: str) -> None:
	question = task.question if len(task.question) <= 80 else task.question[:79] + "…"
	frappe.get_doc(
		{
			"doctype": "Notification Log",
			"type": "Alert",
			"for_user": task.owner,
			"subject": escape_html(subject.format(question)),
			"document_type": doctype,
			"document_name": name,
		}
	).insert(ignore_permissions=True)
