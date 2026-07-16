app_name = "whatsapp_helpdesk"
app_title = "WhatsApp Helpdesk"
app_publisher = "SolvFast"
app_description = "WhatsApp (WAPilot) integration for Frappe Helpdesk"
app_email = "dev@solvfast.com"
app_license = "mit"

# Apps
# ------------------

required_apps = ["helpdesk"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "whatsapp_helpdesk",
# 		"logo": "/assets/whatsapp_helpdesk/logo.png",
# 		"title": "WhatsApp Helpdesk",
# 		"route": "/whatsapp_helpdesk",
# 		"has_permission": "whatsapp_helpdesk.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/whatsapp_helpdesk/css/whatsapp_helpdesk.css"
# app_include_js = "/assets/whatsapp_helpdesk/js/whatsapp_helpdesk.js"

# include js, css files in header of web template
# web_include_css = "/assets/whatsapp_helpdesk/css/whatsapp_helpdesk.css"
# web_include_js = "/assets/whatsapp_helpdesk/js/whatsapp_helpdesk.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "whatsapp_helpdesk/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "whatsapp_helpdesk/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "whatsapp_helpdesk.utils.jinja_methods",
# 	"filters": "whatsapp_helpdesk.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "whatsapp_helpdesk.install.before_install"
# after_install = "whatsapp_helpdesk.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "whatsapp_helpdesk.uninstall.before_uninstall"
# after_uninstall = "whatsapp_helpdesk.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "whatsapp_helpdesk.utils.before_app_install"
# after_app_install = "whatsapp_helpdesk.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "whatsapp_helpdesk.utils.before_app_uninstall"
# after_app_uninstall = "whatsapp_helpdesk.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "whatsapp_helpdesk.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

override_doctype_class = {
	"HD Ticket": "whatsapp_helpdesk.overrides.hd_ticket.WhatsAppHDTicket",
	"Assignment Rule": "whatsapp_helpdesk.overrides.assignment_rule.SafeAssignmentRule",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Communication": {
		"after_insert": "whatsapp_helpdesk.events.on_communication_after_insert",
	},
}

# Fixtures
# --------
fixtures = [
	{
		"doctype": "Custom Field",
		"filters": {
			"name": ["in", ["HD Ticket-custom_whatsapp_chat_id", "HD Ticket-custom_whatsapp_number"]],
		},
	},
]

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"whatsapp_helpdesk.tasks.all"
# 	],
# 	"daily": [
# 		"whatsapp_helpdesk.tasks.daily"
# 	],
# 	"hourly": [
# 		"whatsapp_helpdesk.tasks.hourly"
# 	],
# 	"weekly": [
# 		"whatsapp_helpdesk.tasks.weekly"
# 	],
# 	"monthly": [
# 		"whatsapp_helpdesk.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "whatsapp_helpdesk.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "whatsapp_helpdesk.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "whatsapp_helpdesk.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["whatsapp_helpdesk.utils.before_request"]
# after_request = ["whatsapp_helpdesk.utils.after_request"]

# Job Events
# ----------
# before_job = ["whatsapp_helpdesk.utils.before_job"]
# after_job = ["whatsapp_helpdesk.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"whatsapp_helpdesk.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

