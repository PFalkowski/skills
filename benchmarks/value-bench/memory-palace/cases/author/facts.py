G = {}
G["web"] = """
port|staging Postgres port|staging DB port|the staging Postgres now listens on {v}
host|payments API hostname in staging|staging payments host|the payments API in staging answers at {v}
number|public API rate limit in requests per minute|API rate cap per minute|the public API is capped at {v} requests per minute
word|session cache profile name|cache profile for sessions|the session cache profile is called {v}
tag|checkout service image tag|checkout image version|the checkout service image is tagged {v}
name|owner of the API gateway|person who owns the gateway|{v} owns the API gateway now
token|secret name of the webhook signing key|webhook signing secret name|the webhook signing key lives in a secret called {v}
code|ticket for the gateway migration|gateway migration ticket|the gateway migration is tracked under {v}
date|cutover time for the old login endpoint|old login endpoint shutoff time|the old login endpoint gets switched off at {v}
channel|chat channel for API incidents|API incident channel|API incidents get discussed in {v}
window|web tier maintenance window|web tier patching slot|the web tier maintenance window is {v}
number|search request timeout in milliseconds|search timeout in ms|search requests time out after {v} ms
"""
G["pipe"] = """
host|Kafka broker host for the ingest pipeline|ingest Kafka host|the ingest pipeline reads from the Kafka broker at {v}
port|metrics collector port|port of the metrics collector|the metrics collector listens on {v}
number|nightly ETL batch size in rows|ETL rows per batch|the nightly ETL job handles {v} rows per batch
word|dead-letter queue name|name of the failed-events queue|failed events land in a queue called {v}
tag|Airflow image version tag|Airflow image tag|we run the Airflow image tagged {v}
name|data steward for the customer tables|steward of the customer tables|{v} is the data steward for the customer tables
token|key id of the warehouse loader service account|warehouse loader key id|the warehouse loader authenticates with key id {v}
code|budget code of the data platform team|data platform budget code|the data platform budget code is {v}
date|schema freeze deadline|deadline for freezing the schema|the schema freeze kicks in at {v}
channel|pipeline alerts chat channel|channel for pipeline alerts|pipeline alerts are posted in {v}
window|events table backfill window|allowed backfill hours|backfills are only allowed during {v}
number|raw log retention in days|how long raw logs are kept, in days|raw logs are kept for {v} days
"""
G["mobile"] = """
tag|iOS beta build tag|build tag of the iOS beta|the iOS beta is build {v}
code|Jira key for the Android crash investigation|Android crash ticket|the Android crash investigation is tracked as {v}
name|release manager for the mobile app|mobile release manager|{v} is release manager for the mobile app this cycle
date|app store submission deadline|store submission cutoff|we have to submit to the store by {v}
word|mobile release branch name|name of the mobile release branch|the mobile release branch is called {v}
number|maximum APK size in kilobytes|APK size ceiling in KB|the APK must stay under {v} KB
token|signing certificate key id|key id of the signing certificate|the signing certificate has key id {v}
channel|release coordination chat channel|channel where we coordinate releases|release coordination happens in {v}
host|staging push notification server host|push server hostname in staging|the staging push notification server is at {v}
port|local mock server port for the app|port of the app's local mock server|the app's local mock server runs on {v}
window|TestFlight reviewer availability window|time the TestFlight reviewers are free|the TestFlight reviewers are available {v}
word|feature flag cohort name|rollout cohort name|the first rollout cohort is called {v}
"""
G["infra"] = """
host|bastion host|jump box hostname|the bastion host is {v}
port|SSH port on the jump box|jump box SSH port|SSH on the jump box listens on {v}
word|Terraform workspace name|name of the Terraform workspace|we use a Terraform workspace called {v}
tag|base AMI tag|tag of the base machine image|the base AMI is tagged {v}
name|infrastructure on-call engineer this week|this week's infra on-call|{v} has infrastructure on-call this week
token|load balancer certificate serial|serial of the load balancer cert|the load balancer certificate serial is {v}
code|cloud account cost center|cost center of the cloud account|the cloud account bills to cost center {v}
date|TLS certificate expiry|time the TLS cert expires|the TLS certificate expires at {v}
channel|outage chat channel|channel for outages|outages are coordinated in {v}
window|database cluster backup window|cluster backup slot|the database cluster backs up during {v}
number|build volume disk quota in gigabytes|build disk quota in GB|the build volume has a quota of {v} GB
number|autoscaling maximum instance count|max instances for autoscaling|autoscaling tops out at {v} instances
"""
G["hiring"] = """
name|hiring manager for the backend role|backend hiring manager|{v} is the hiring manager for the backend role
code|requisition number for the SRE opening|SRE requisition number|the SRE opening is requisition {v}
date|final interview panel time|time of the final interview panel|the final interview panel is at {v}
window|candidate call slot|slot for the candidate call|the candidate call is booked for {v}
channel|hiring discussion chat channel|channel for hiring talk|hiring discussions happen in {v}
word|applicant tracking board name|name of the applicant board|the applicant tracking board is called {v}
number|offer budget in dollars|budget for the offer in dollars|the offer budget is {v} dollars
name|recruiter for the data role|data role recruiter|{v} is recruiting for the data role
token|referral code for the open roles|referral code|our referral code for the open roles is {v}
host|take-home assignment server host|host of the take-home exercise|the take-home exercise is served from {v}
tag|coding exercise repository version tag|version of the coding exercise repo|the coding exercise repo is at tag {v}
port|coding exercise server port|port of the coding exercise server|the coding exercise server uses port {v}
"""
G["rituals"] = """
window|team retrospective slot|retro time slot|the team retro is {v}
channel|daily standup chat channel|standup channel|standup notes go to {v}
name|scrum facilitator this sprint|who facilitates this sprint|{v} is facilitating scrum this sprint
word|Friday demo series name|name of the Friday demo series|the Friday demos are branded as {v}
date|sprint planning day and time|time of sprint planning|sprint planning is at {v}
number|standup timebox in seconds|how long standup may run, in seconds|standup is timeboxed to {v} seconds
code|sprint goal ticket|ticket for the sprint goal|the sprint goal ticket is {v}
host|team wiki hostname|host of the team wiki|the team wiki now lives at {v}
token|retro board access key|key for the retro board|the retro board key is {v}
tag|sprint report template version tag|version of the sprint report template|the sprint report template is at {v}
name|note taker for the team meeting|team meeting note taker|{v} takes the notes at the team meeting
port|team dashboard port|port of the team dashboard|the team dashboard is served on {v}
"""
G["personal"] = """
word|editor theme|my editor theme|my editor theme is {v}
word|shell alias for deploys|deploy shell alias|my deploy shell alias is {v}
number|terminal scrollback length in lines|scrollback lines|my terminal keeps {v} lines of scrollback
tag|pinned Node version|Node version I pin|I pin Node to {v}
token|git signing key id|my commit signing key id|my commit signing key id is {v}
host|personal dev VM hostname|dev VM host|my dev VM is called {v}
port|dev server port I use locally|my local dev server port|my local dev server runs on {v}
name|pairing buddy|person I pair with|{v} is my pairing buddy
code|side project code|code of my side project|my side project goes by code {v}
channel|personal reminders channel|my reminders channel|I keep reminders in {v}
window|daily focus hours|my focus hours|my focus hours are {v}
date|side project demo date|date of my side project demo|I'm demoing my side project at {v}
"""
G["vendor"] = """
name|vendor contact at the monitoring provider|monitoring vendor contact|our contact at the monitoring vendor is {v}
code|contract number with the CDN vendor|CDN contract number|the CDN contract number is {v}
date|logging contract renewal date|when the logging contract renews|the logging contract renews at {v}
host|vendor sandbox hostname|host of the vendor's sandbox|the vendor sandbox is at {v}
port|vendor webhook relay port|port of the vendor's webhook relay|the vendor's webhook relay listens on {v}
token|API key id for the email provider|email provider key id|our email provider key id is {v}
number|design tool seat count|number of design tool seats|we pay for {v} design tool seats
tag|payment vendor SDK version tag|payment SDK tag|we're on payment SDK {v}
word|support plan tier name|name of the support tier|our support plan tier is called {v}
channel|shared chat channel with the vendor|channel we share with the vendor|we share {v} with the vendor
window|vendor support hours|hours the vendor support is staffed|the vendor support is staffed during {v}
number|invoice dispute limit in dollars|dispute threshold in dollars|we can dispute invoices over {v} dollars
"""
G["incident"] = """
code|postmortem ticket|ticket for the postmortem|the postmortem lives in ticket {v}
name|incident commander for last week's outage|last week's incident commander|{v} was incident commander for last week's outage
date|deadline for the postmortem action items|action items due date|the postmortem action items are due {v}
channel|incident war room channel|war room channel|the war room was {v}
word|failover runbook name|name of the failover runbook|the failover runbook is called {v}
host|host that failed during the incident|failed host|the host that failed was {v}
number|peak error count during the outage|worst error count|errors peaked at {v}
tag|hotfix build tag|tag of the hotfix|the hotfix build is tagged {v}
token|alert rule id that missed the outage|id of the alert rule that stayed silent|the alert rule that stayed silent has id {v}
window|outage window|time slot of the outage|the outage window was {v}
port|port of the leaking service|leaking service port|the leaking service sits on {v}
name|scribe for the incident review|incident review scribe|{v} is scribing the incident review
"""
G["cicd"] = """
word|CI runner label|label of the CI runner|our CI runner label is {v}
tag|builder image tag|tag of the builder image|the builder image is tagged {v}
number|build cache TTL in seconds|cache lifetime in seconds|the build cache lives {v} seconds
host|artifact registry hostname|artifact registry host|the artifact registry is at {v}
port|local registry mirror port|registry mirror port|the registry mirror listens on {v}
token|deploy token name|name of the deploy token|the deploy token is called {v}
code|pipeline project code|project code of the pipeline|the pipeline project code is {v}
name|release reviewer|reviewer for the release|{v} reviews the release
channel|build failure chat channel|channel for build failures|build failures are posted to {v}
window|nightly build window|time of the nightly build|the nightly build runs {v}
date|code freeze date|freeze date|code freeze starts at {v}
word|deploy environment name|name of the deploy environment|the deploy environment is named {v}
"""
G["security"] = """
name|security champion on the team|team security champion|{v} is our security champion
code|penetration test ticket|pen test ticket|the penetration test is ticket {v}
date|key rotation deadline|deadline to rotate the keys|keys must be rotated by {v}
token|audit log signer key id|key id for signing audit logs|the audit log signer key id is {v}
word|Vault namespace name|name of the Vault namespace|our Vault namespace is {v}
host|secrets broker host|hostname of the secrets broker|the secrets broker is at {v}
port|SIEM syslog receiver port|syslog receiver port|the SIEM syslog receiver is on {v}
tag|vulnerability scanner image tag|scanner image version|the scanner image is tagged {v}
channel|security report chat channel|channel for security reports|security reports go to {v}
window|weekly vulnerability scan window|time the weekly scan runs|the weekly vulnerability scan runs {v}
number|password rotation period in days|how often passwords rotate, in days|passwords rotate every {v} days
number|failed login lockout threshold|lockout threshold for failed logins|accounts lock after {v} failed logins
"""
G["db"] = """
host|reporting replica host|replica host for reporting|the reporting replica is {v}
port|pgbouncer port|connection pooler port|pgbouncer listens on {v}
number|database connection limit|max database connections|the connection limit is {v}
word|read-only database role name|name of the read-only role|the read-only role is called {v}
tag|migration tool version tag|migration tool tag|the migration tool is pinned at {v}
name|database administrator on duty|DBA on duty|{v} is the DBA on duty
token|latest snapshot id|id of the newest snapshot|the latest snapshot id is {v}
code|schema migration ticket|ticket for the schema migration|the schema migration is under {v}
date|new cluster cutover date|date of the new cluster cutover|we cut over to the new cluster at {v}
channel|database team chat channel|DB team channel|the database team hangs out in {v}
window|vacuum window|time the vacuum may run|vacuum may run during {v}
number|slow query threshold in milliseconds|slow query cutoff in ms|queries slower than {v} ms get logged
"""
G["frontend"] = """
port|Storybook server port|port for Storybook|Storybook runs on {v}
host|design preview hostname|host of the design preview|the design preview is hosted at {v}
word|CSS theme name|name of the CSS theme|the CSS theme is called {v}
tag|component library version tag|component library tag|the component library is at {v}
name|design lead|lead designer|{v} is the design lead
token|Figma file key|key of the Figma file|the Figma file key is {v}
code|dark mode rollout ticket|ticket for the dark mode rollout|the dark mode rollout is ticket {v}
date|new landing page launch time|launch time of the landing page|the new landing page launches at {v}
channel|frontend chat channel|channel for frontend talk|frontend talk lives in {v}
window|weekly design review slot|design review time|the design review slot is {v}
number|JavaScript bundle size budget in kilobytes|bundle budget in KB|the bundle budget is {v} KB
word|redesign feature flag name|name of the redesign flag|the redesign flag is called {v}
"""
G["ml"] = """
host|GPU box hostname|name of the GPU machine|the GPU box is {v}
port|model server port|port of the model server|the model server listens on {v}
number|training batch size|batch size for training|training uses a batch size of {v}
word|experiment name|name of the current experiment|the current experiment is called {v}
tag|model checkpoint tag|checkpoint tag|the best checkpoint is tagged {v}
name|labeling lead|head of the labeling effort|{v} leads the labeling effort
token|dataset bucket access key id|bucket access key id|the dataset bucket key id is {v}
code|research grant code|grant code|our grant code is {v}
date|workshop paper deadline|deadline of the workshop paper|the workshop paper is due {v}
channel|ML team chat channel|machine learning channel|the ML team talks in {v}
window|GPU reservation window|time we hold the GPUs|our GPU reservation is {v}
number|maximum context length in tokens|context limit in tokens|the context limit is {v} tokens
"""
G["obs"] = """
host|Grafana hostname|host of Grafana|Grafana is served from {v}
port|Prometheus port|port of Prometheus|Prometheus listens on {v}
number|p99 latency alert threshold in milliseconds|latency alert threshold in ms|the p99 latency alert fires above {v} ms
word|main dashboard name|name of the main dashboard|the main dashboard is called {v}
tag|OpenTelemetry collector version tag|collector tag|the OpenTelemetry collector is at {v}
name|SLO owner|owner of the SLOs|{v} owns the SLOs
token|paging policy id|id of the paging policy|the paging policy id is {v}
code|alert cleanup ticket|ticket for the alert cleanup|the alert cleanup is ticket {v}
date|SLO review date|date of the SLO review|the SLO review is at {v}
channel|alerts chat channel|channel for alerts|alerts go to {v}
window|paging quiet hours|quiet hours for paging|paging is quiet during {v}
number|trace sampling rate in samples per ten thousand|trace sampling per ten thousand|we sample {v} traces per ten thousand
"""
G["oss"] = """
tag|release candidate tag|tag of the release candidate|the release candidate is {v}
name|maintainer reviewing the big pull request|maintainer on the big PR|{v} is reviewing the big pull request
word|long-lived branch name for the 3.x line|name of the 3.x branch|the 3.x line lives on a branch called {v}
code|milestone code for the 4.0 release|4.0 milestone code|the 4.0 milestone is {v}
date|v2 API deprecation date|when the v2 API is deprecated|the v2 API gets deprecated at {v}
channel|contributors chat channel|channel for contributors|contributors chat in {v}
token|package registry token name|name of the registry token|the registry token is called {v}
host|documentation site host|host of the docs site|the docs site is at {v}
port|docs dev server port|port of the docs dev server|the docs dev server runs on {v}
number|maximum wheel size in kilobytes|wheel size limit in KB|wheels must stay under {v} KB
window|community call time|time of the community call|the community call is {v}
word|changelog label name|name of the changelog label|the changelog label is {v}
"""
G["qa"] = """
host|test environment hostname|host of the test environment|the test environment is {v}
port|mock payment gateway port|port of the mock payment gateway|the mock payment gateway listens on {v}
number|flaky test retry count|how many times flaky tests retry|flaky tests retry up to {v} times
word|smoke test suite tag|tag of the smoke suite|the smoke suite is tagged {v}
tag|Playwright image version tag|Playwright image tag|the Playwright image is at {v}
name|QA lead|lead of QA|{v} is the QA lead
token|test account id|id of the shared test account|the shared test account id is {v}
code|flaky login test bug ticket|ticket for the flaky login test|the flaky login test is bug {v}
date|regression sign-off time|when regression gets signed off|regression sign-off is at {v}
channel|QA chat channel|channel for QA|QA chatter goes to {v}
window|test freeze window|time of the test freeze|the test freeze runs {v}
number|end-to-end test timeout in seconds|E2E timeout in seconds|end-to-end tests time out after {v} seconds
"""
G["netit"] = """
host|VPN gateway host|hostname of the VPN gateway|the VPN gateway is {v}
port|VPN endpoint port|port of the VPN endpoint|the VPN endpoint listens on {v}
word|VPN profile name|name of the VPN profile|the VPN profile is called {v}
name|office IT administrator|who handles office IT|{v} handles office IT
token|office router serial number|serial of the office router|the office router serial is {v}
code|new switches asset code|asset code for the new switches|the new switches are asset {v}
date|Wi-Fi upgrade date|when the Wi-Fi gets upgraded|the Wi-Fi upgrade happens at {v}
channel|helpdesk chat channel|channel for the helpdesk|the helpdesk is in {v}
window|network maintenance window|time of network maintenance|network maintenance happens {v}
number|office bandwidth cap in megabits per second|bandwidth cap in Mbps|the office bandwidth cap is {v} Mbps
tag|router firmware version tag|firmware tag of the router|the router runs firmware {v}
port|printer server port|port of the print server|the print server uses {v}
"""
G["product"] = """
name|product manager for the beta|beta product manager|{v} is the product manager for the beta
code|onboarding epic code|epic for onboarding|the onboarding epic is {v}
date|beta launch time|when the beta launches|the beta launches at {v}
channel|product chat channel|channel for product talk|product talk lives in {v}
word|project codename|codename of the project|the project's codename is {v}
host|docs preview hostname|host of the docs preview|the docs preview is at {v}
port|product demo server port|port of the demo server|the demo server runs on {v}
number|target beta user count|how many beta users we want|we are aiming for {v} beta users
tag|API spec version tag|API spec tag|the API spec is tagged {v}
token|analytics property id|id of the analytics property|the analytics property id is {v}
window|customer demo slot|slot for the customer demo|the customer demo is {v}
word|pricing plan name|name of the pricing plan|the new pricing plan is called {v}
"""
G["iot"] = """
host|MQTT broker host|host of the MQTT broker|the MQTT broker is {v}
port|MQTT broker port|port of the MQTT broker|the MQTT broker listens on {v}
tag|sensor firmware tag|firmware tag for the sensors|the sensors run firmware {v}
word|device profile name|name of the device profile|the device profile is called {v}
token|test sensor serial number|serial of the test sensor|the test sensor serial is {v}
number|sampling interval in milliseconds|sensor sampling interval in ms|the sensors sample every {v} ms
name|hardware lead|lead of the hardware team|{v} leads hardware
code|sensor purchase order code|purchase order for the sensors|the sensor purchase order is {v}
date|field test date|date of the field test|the field test is at {v}
channel|firmware chat channel|channel for firmware|firmware talk goes to {v}
window|OTA update window|over-the-air update window|OTA updates may go out {v}
number|battery cutoff in millivolts|low battery cutoff in mV|the low battery cutoff is {v} mV
"""
G["billing"] = """
code|Q3 pilot budget code|budget code for the Q3 pilot|the Q3 pilot budget code is {v}
name|finance contact for the team|our finance contact|{v} is our finance contact
date|invoice cutoff time|when invoices get cut off|the invoice cutoff is {v}
host|billing sandbox hostname|host of the billing sandbox|the billing sandbox is {v}
port|invoicing service port|port of the invoicing service|the invoicing service listens on {v}
token|payment provider test key name|name of the payment test key|the payment provider test key is named {v}
word|pricing tier internal name|internal name of the pricing tier|the top pricing tier is internally {v}
number|monthly cloud spend cap in dollars|spend cap per month in dollars|the monthly spend cap is {v} dollars
tag|billing schema version tag|schema tag of the billing database|the billing schema is at {v}
channel|billing chat channel|channel for billing|billing questions go to {v}
window|reconciliation window|time for reconciliation|reconciliation runs {v}
number|refund approval limit in dollars|refund limit in dollars|refunds above {v} dollars need approval
"""
G["onboard"] = """
name|buddy for the new engineer|new engineer's buddy|{v} is the new engineer's buddy
host|onboarding wiki host|host of the onboarding wiki|the onboarding wiki is at {v}
word|starter repository name|name of the starter repo|the starter repo is called {v}
code|laptop setup ticket|ticket for laptop setup|the laptop setup ticket is {v}
date|new hire start date and time|when the new hire starts|the new hire starts at {v}
channel|onboarding chat channel|channel for onboarding|onboarding chat is in {v}
token|sandbox org invite code|invite code for the sandbox org|the sandbox org invite code is {v}
number|number of onboarding checklist tasks|how many onboarding tasks there are|the onboarding checklist has {v} tasks
tag|dev container image version tag|dev container tag|the dev container image is {v}
port|local dev stack port|port of the local dev stack|the local dev stack serves on {v}
window|orientation session slot|time of orientation|orientation is {v}
word|mentoring program name|name of the mentoring program|the mentoring program is called {v}
"""
G["marketing"] = """
host|CMS hostname|host of the CMS|the CMS is at {v}
port|preview server port for the site|site preview port|the site preview listens on {v}
word|campaign name|name of the campaign|the campaign is called {v}
code|campaign budget code|budget code for the campaign|the campaign budget code is {v}
name|copy editor|editor for the copy|{v} is the copy editor
date|announcement publish time|when the announcement goes out|the announcement is published at {v}
channel|marketing chat channel|channel for marketing|marketing chatter goes to {v}
token|ad tracking id|id for ad tracking|the ad tracking id is {v}
tag|site build tag|tag of the site build|the site build is tagged {v}
window|newsletter send window|time of the newsletter send|the newsletter goes out {v}
number|newsletter subscriber count|number of newsletter subscribers|the newsletter has {v} subscribers
number|image upload size limit in kilobytes|upload limit in KB|the image upload limit is {v} KB
"""
G["legal"] = """
name|data protection officer|DPO|{v} is our data protection officer
code|audit ticket|ticket for the audit|the audit is tracked as {v}
date|external audit date|date of the external audit|the external audit is at {v}
word|data retention policy name|name of the retention policy|the retention policy is called {v}
host|compliance portal host|host of the compliance portal|the compliance portal is {v}
token|data processing agreement id|id of the processing agreement|the data processing agreement id is {v}
channel|compliance chat channel|channel for compliance|compliance questions go to {v}
window|auditor access window|time auditors have access|the auditors have access {v}
number|data retention period in months|retention in months|we retain records for {v} months
tag|policy document version tag|version tag of the policy|the policy document is at {v}
port|compliance portal port|port of the compliance portal|the compliance portal listens on {v}
name|outside counsel contact|contact at outside counsel|our contact at outside counsel is {v}
"""
