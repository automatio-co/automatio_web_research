app_name = "automatio_web_research"
app_title = "Automatio Web Research"
app_publisher = "Automatio"
app_description = "Ask a question about a record, and an AI agent looks it up on the web"
app_email = "support@automatio.ai"
app_license = "mit"
app_logo_url = "/assets/automatio_web_research/images/logo.png"

app_include_js = "/assets/automatio_web_research/js/ask.js"

scheduler_events = {
	"cron": {
		"* * * * *": ["automatio_web_research.research.follow_open_tasks"],
	},
}
