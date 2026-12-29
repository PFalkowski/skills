# Banks for the L2 to L5 rows. L23 lists facts.py facts with an L2 role description and an
# L3 paraphrase. SIB lists the levels-only sibling families for L4 and L5.

L23 = [
    # group, facts.py label, L2 role, L3 paraphrase
    ("web", "staging Postgres port", "the port the staging Postgres listens on", "which TCP socket the pre-prod SQL server answers on"),
    ("web", "payments API hostname in staging", "the hostname of the payments API in staging", "the machine for charging cards in pre-prod"),
    ("web", "session cache profile name", "the name of the session cache profile", "the storage preset for logged-in users' state"),
    ("web", "owner of the API gateway", "the person who owns the API gateway", "the engineer accountable for the edge proxy in front of our services"),
    ("web", "cutover time for the old login endpoint", "the cutover time for the old login endpoint", "when the legacy sign-in route is retired"),

    ("pipe", "Kafka broker host for the ingest pipeline", "the Kafka broker host the ingest pipeline reads from", "the streaming server our intake job pulls events off"),
    ("pipe", "metrics collector port", "the port of the metrics collector", "the socket number our telemetry gatherer accepts data on"),
    ("pipe", "dead-letter queue name", "the name of the dead-letter queue", "the topic that rejected messages get parked in"),
    ("pipe", "data steward for the customer tables", "the data steward for the customer tables", "the person in charge of the client account information"),

    ("mobile", "iOS beta build tag", "the build tag of the iOS beta", "which iPhone preview release testers should install"),
    ("mobile", "release manager for the mobile app", "the release manager for the mobile app", "the person shepherding our phone software out to the stores"),
    ("mobile", "local mock server port for the app", "the port of the app's local mock server", "the TCP socket number the offline fake backend uses on a laptop"),
    ("mobile", "TestFlight reviewer availability window", "the window when the TestFlight reviewers are available", "the hours Apple's beta checkers can look at builds"),

    ("infra", "bastion host", "the bastion host", "the machine we SSH through to reach the private network"),
    ("infra", "SSH port on the jump box", "the SSH port on the jump box", "the TCP number for secure shell on the bastion"),
    ("infra", "Terraform workspace name", "the Terraform workspace name", "the infrastructure-as-code environment to switch into"),
    ("infra", "database cluster backup window", "the database cluster backup window", "the hours the SQL nodes are copied for safekeeping"),
    ("infra", "TLS certificate expiry", "when the TLS certificate expires", "when the HTTPS credential on our edge lapses"),

    ("hiring", "hiring manager for the backend role", "the hiring manager for the backend role", "the person deciding who gets the server-side engineering job"),
    ("hiring", "requisition number for the SRE opening", "the requisition number of the SRE opening", "the HR reference for the reliability engineer vacancy"),
    ("hiring", "candidate call slot", "the candidate call slot", "the window for the phone screen with the applicant"),
    ("hiring", "coding exercise server port", "the port of the coding exercise server", "the socket the programming-test box answers on"),
    ("hiring", "final interview panel time", "the final interview panel time", "when the closing round of hiring conversations starts"),

    ("rituals", "team retrospective slot", "the team retrospective slot", "the window for our end-of-sprint look-back meeting"),
    ("rituals", "daily standup chat channel", "the daily standup chat channel", "the room where morning sync updates get posted"),
    ("rituals", "scrum facilitator this sprint", "the scrum facilitator this sprint", "the person running our agile ceremonies for the iteration"),
    ("rituals", "team wiki hostname", "the team wiki hostname", "the machine of our group's knowledge base"),
    ("rituals", "sprint planning day and time", "when sprint planning is", "the moment our iteration kickoff starts"),

    ("personal", "editor theme", "my editor theme", "the color scheme I code in"),
    ("personal", "pinned Node version", "the Node version I pin", "the JavaScript runtime release I lock to"),
    ("personal", "pairing buddy", "my pairing buddy", "the colleague I share a keyboard with"),
    ("personal", "daily focus hours", "my daily focus hours", "the window when I'm heads-down and not to be disturbed"),
    ("personal", "side project demo date", "when my side project demo is", "the time I show off my hobby app"),

    ("vendor", "contract number with the CDN vendor", "the CDN contract number", "the agreement reference for our content delivery supplier"),
    ("vendor", "vendor sandbox hostname", "the vendor sandbox hostname", "the machine of the supplier's test playground"),
    ("vendor", "vendor webhook relay port", "the port of the vendor's webhook relay", "the TCP socket number the supplier's callback forwarder accepts traffic on"),
    ("vendor", "vendor support hours", "the vendor support hours", "the window when the supplier's helpdesk picks up"),
    ("vendor", "design tool seat count", "the design tool seat count", "how many licences we buy for the mock-up software"),

    ("incident", "postmortem ticket", "the postmortem ticket", "the issue where the after-action write-up is tracked"),
    ("incident", "failover runbook name", "the failover runbook name", "the playbook title for switching to the standby"),
    ("incident", "host that failed during the incident", "the host that failed during the incident", "the machine that went down in the outage"),
    ("incident", "hotfix build tag", "the hotfix build tag", "the version of the emergency patch release"),
    ("incident", "peak error count during the outage", "the peak error count during the outage", "the highest number of failures we saw in that incident"),

    ("cicd", "CI runner label", "the CI runner label", "the agent selector our pipelines schedule jobs onto"),
    ("cicd", "artifact registry hostname", "the artifact registry hostname", "the machine where compiled packages get pushed"),
    ("cicd", "build failure chat channel", "the build failure chat channel", "the room where broken pipeline alerts show up"),
    ("cicd", "nightly build window", "the nightly build window", "the hours the after-dark compile job may use"),

    ("security", "security champion on the team", "our security champion", "the engineer who advocates for safe coding practices in our group"),
    ("security", "penetration test ticket", "the penetration test ticket", "the issue reference for the hired-hacker assessment"),
    ("security", "Vault namespace name", "our Vault namespace", "the secrets-store partition we work in"),
    ("security", "SIEM syslog receiver port", "the SIEM syslog receiver port", "the TCP socket number our threat-monitoring collector listens on"),
    ("security", "weekly vulnerability scan window", "the weekly vulnerability scan window", "the hours the automated weakness sweep is allowed"),
    ("security", "failed login lockout threshold", "the failed login lockout threshold", "how many wrong passwords get a user barred"),

    ("db", "reporting replica host", "the reporting replica host", "the read copy of the database that analytics queries hit"),
    ("db", "pgbouncer port", "the pgbouncer port", "the TCP socket number of the Postgres multiplexing proxy"),
    ("db", "read-only database role name", "the read-only database role name", "the Postgres account that can query but not write"),
    ("db", "database administrator on duty", "the DBA on duty", "the person looking after the Postgres servers right now"),
    ("db", "new cluster cutover date", "the cluster cutover time", "when the move onto the replacement Postgres nodes happens"),

    ("frontend", "Storybook server port", "the Storybook server port", "the socket number of our UI component sandbox"),
    ("frontend", "design preview hostname", "the design preview hostname", "the machine where mock-ups can be looked at"),
    ("frontend", "design lead", "the design lead", "the person heading up the visual and UX work"),
    ("frontend", "weekly design review slot", "the weekly design review slot", "the window when mock-ups get critiqued together"),
    ("frontend", "new landing page launch time", "the landing page launch time", "when the redesigned welcome screen of our website goes live"),

    ("ml", "GPU box hostname", "the GPU box hostname", "the server with the graphics cards for training"),
    ("ml", "model server port", "the model server port", "the socket the inference endpoint answers on"),
    ("ml", "experiment name", "the experiment name", "the title of the training trial in progress"),
    ("ml", "labeling lead", "the labeling lead", "the person coordinating the data annotators"),
    ("ml", "training batch size", "the training batch size", "how many examples go through the network per step"),

    ("obs", "Grafana hostname", "the Grafana hostname", "the machine our dashboards UI lives on"),
    ("obs", "Prometheus port", "the Prometheus port", "the TCP socket number of the metrics scraper"),
    ("obs", "SLO owner", "the SLO owner", "the person accountable for our service-level objectives"),
    ("obs", "paging quiet hours", "the paging quiet hours", "the window when nobody gets woken by alerts"),
    ("obs", "SLO review date", "when the SLO review takes place", "the time we go over our service-level objectives"),

    ("oss", "release candidate tag", "the release candidate tag", "the version string of the pre-final build"),
    ("oss", "maintainer reviewing the big pull request", "the maintainer reviewing the big pull request", "the person looking over the huge contribution"),
    ("oss", "documentation site host", "the documentation site host", "the server name where our manual is published"),
    ("oss", "contributors chat channel", "the contributors chat channel", "the room where outside helpers talk"),
    ("oss", "v2 API deprecation date", "the time the v2 API gets deprecated", "the cutoff for the second-version interface"),

    ("qa", "test environment hostname", "the test environment hostname", "the machine of the QA stage"),
    ("qa", "mock payment gateway port", "the port of the mock payment gateway", "the socket number of the fake card processor"),
    ("qa", "QA lead", "the QA lead", "the person heading quality assurance"),
    ("qa", "test freeze window", "the test freeze window", "the hours when no changes may land on the QA stage"),
    ("qa", "flaky test retry count", "the flaky test retry count", "the number of extra attempts an unreliable check gets"),

    ("netit", "VPN gateway host", "the VPN gateway host", "the server name of our remote-access tunnel endpoint"),
    ("netit", "office IT administrator", "the office IT administrator", "the person in charge of our workplace computers"),
    ("netit", "network maintenance window", "the network maintenance window", "the hours when the routers and switches may be taken down for upkeep"),
    ("netit", "printer server port", "the print server port", "the TCP socket number for sending documents to the office copiers"),
    ("netit", "Wi-Fi upgrade date", "the time of the Wi-Fi upgrade", "the moment the wireless network refresh starts"),

    ("product", "product manager for the beta", "the product manager for the beta", "the PM running the early-access programme"),
    ("product", "project codename", "the project codename", "the internal nickname we use for this effort"),
    ("product", "docs preview hostname", "the docs preview hostname", "the machine where draft help pages can be read"),
    ("product", "customer demo slot", "the customer demo slot", "the window booked to walk the client through the product"),
    ("product", "beta launch time", "the beta launch time", "the moment early access starts"),
    ("product", "target beta user count", "the target beta user count", "the number of early-access sign-ups we're shooting for"),

    ("iot", "MQTT broker host", "the MQTT broker host", "the server name of the message hub our devices publish to"),
    ("iot", "sensor firmware tag", "the sensor firmware tag", "the version of the embedded software on the detectors"),
    ("iot", "device profile name", "the device profile name", "the provisioning preset for the gadgets"),
    ("iot", "hardware lead", "the hardware lead", "the person heading the electronics group"),
    ("iot", "field test date", "when the field test is", "the time the outdoor trial starts"),

    ("billing", "finance contact for the team", "our finance contact", "the person in accounting we go to with money questions"),
    ("billing", "billing sandbox hostname", "the billing sandbox hostname", "the machine of the invoicing test playground"),
    ("billing", "invoicing service port", "the invoicing service port", "the TCP socket number of the component that issues customer charges"),
    ("billing", "reconciliation window", "the reconciliation window", "the hours when the books are matched against the bank"),
    ("billing", "invoice cutoff time", "the invoice cutoff time", "the moment the billing period is due to close"),

    ("onboard", "buddy for the new engineer", "the buddy assigned to the engineer who is joining", "the colleague guiding the hire who joins us"),
    ("onboard", "onboarding wiki host", "the onboarding wiki host", "the server name of the welcome guide for joiners"),
    ("onboard", "starter repository name", "the starter repository name", "the template project people clone on day one"),
    ("onboard", "orientation session slot", "the orientation session slot", "the hours for the welcome briefing"),
    ("onboard", "new hire start date and time", "when the incoming hire starts", "the moment our incoming colleague is due to begin"),

    ("marketing", "CMS hostname", "the CMS hostname", "the machine of the content management system"),
    ("marketing", "campaign name", "the campaign name", "the title of the promo push"),
    ("marketing", "copy editor", "the copy editor", "the person who polishes our wording"),
    ("marketing", "newsletter send window", "the newsletter send window", "the hours the email digest is mailed"),
    ("marketing", "newsletter subscriber count", "the newsletter subscriber count", "how big our email digest audience is"),

    ("legal", "data protection officer", "the data protection officer", "the person responsible for privacy compliance"),
    ("legal", "compliance portal host", "the compliance portal host", "the server name of the regulatory paperwork site"),
    ("legal", "data retention policy name", "the data retention policy name", "the title of the rule for keeping and deleting information"),
    ("legal", "auditor access window", "the auditor access window", "the hours the external inspectors may look at our systems"),
]

# Sibling families for L4 and L5: one fact stated for three qualifiers.
# id: (group, kind, label, verb phrase before the value, suffix after the value, qualifier types,
#      L4 core description, L5 paraphrased core or None when no plain paraphrase exists)
SIB = [
    ("db", "port", "Postgres port", "Postgres listens on", "", ["env", "region"], "the Postgres port", "the TCP socket number of the main SQL server"),
    ("web", "host", "API base hostname", "the API answers at", "", ["env", "region", "customer"], "the API base hostname", "the machine behind our frontends"),
    ("web", "number", "rate limit in requests per second", "the rate limit is", " requests per second", ["env", "customer"], "the rate limit in requests per second", None),
    ("cicd", "tag", "deployed build tag", "the deployed build is tagged", "", ["env", "region"], "the deployed build tag", "the running version"),
    ("obs", "host", "metrics gateway host", "metrics get pushed to", "", ["env", "region"], "the metrics gateway host", "the telemetry sink's server name"),
    ("infra", "window", "patch window", "the patch window is", "", ["region", "site"], "the patch window", "the server reboot hours"),
    ("ops", "date", "cutover time", "the cutover happens at", "", ["region", "site", "customer"], "the cutover time", "when the switchover starts"),
    ("support", "name", "escalation contact", "escalations go to", "", ["region", "site", "customer"], "the escalation contact", "the person we page when things break"),
    ("obs", "channel", "alerts channel", "alerts land in", "", ["env", "team", "region"], "the alerts channel", "the warnings chat room"),
    ("billing", "code", "cost center", "spend is billed to cost center", "", ["team", "region", "site"], "the cost center", "the charge-back accounting code"),
    ("iot", "port", "sensor gateway port", "the sensor gateway listens on", "", ["site"], "the sensor gateway port", "the device hub's TCP socket number"),
    ("iot", "tag", "controller firmware build", "the controllers run firmware", "", ["site"], "the controller firmware build", "the units' embedded software version"),
    ("netit", "host", "DNS resolver host", "the DNS resolver is", "", ["site", "region"], "the DNS resolver host", "the name-lookup server"),
    ("netit", "number", "uplink cap in Mbps", "the uplink is capped at", " Mbps", ["site"], "the uplink cap in Mbps", None),
    ("security", "token", "signing key id", "signing uses key id", "", ["env", "customer"], "the signing key id", "the identifier of our JWT stamping credential"),
    ("ml", "host", "inference server host", "inference runs on", "", ["env", "region"], "the inference server host", "the machine that answers prediction requests"),
    ("ml", "number", "worker count", "we run", " workers", ["env", "region"], "the worker count", "the number of parallel processes"),
    ("qa", "name", "testing contact", "testing questions go to", "", ["team", "customer", "site"], "the testing contact", "the quality sign-off person"),
    ("product", "date", "launch time", "the launch is at", "", ["region", "customer", "site"], "the launch time", "when it goes live"),
    ("product", "word", "feature flag name", "the feature flag is called", "", ["env", "team"], "the feature flag name", "the rollout toggle"),
    ("ops", "window", "backup window", "backups run during", "", ["region", "site", "env"], "the backup window", "the snapshot hours"),
    ("support", "window", "support hours", "support is staffed", "", ["region", "site", "customer"], "the support hours", "the helpdesk's opening window"),
    ("legal", "code", "contract number", "the contract number is", "", ["customer"], "the contract number", "the agreement reference"),
    ("frontend", "port", "dev server port", "the dev server runs on", "", ["team"], "the dev server port", "the TCP socket number of the local hot-reload app"),
    ("infra", "number", "max replica count", "autoscaling stops at", " replicas", ["env", "region"], "the max replica count", "the scaler's ceiling on copies"),
    ("mobile", "tag", "store build tag", "the build in the store is", "", ["region"], "the store build tag", "the version phones download"),
    ("hr", "name", "office manager", "the office manager is", "", ["site"], "the office manager", "the person running the premises"),
    ("hr", "channel", "local chat channel", "the local channel is", "", ["site"], "the local chat channel", "the room people nearby talk in"),
    ("finance", "number", "travel budget in dollars", "the travel budget is", " dollars", ["site", "team"], "the travel budget in dollars", None),
    ("cicd", "word", "deploy target name", "deploys go to a target called", "", ["env", "region", "team"], "the deploy target name", "the release destination"),
    ("db", "host", "read replica host", "the read replica is", "", ["region", "env"], "the read replica host", "the analytics query server"),
    ("obs", "name", "dashboard owner", "the dashboard is owned by", "", ["team"], "the dashboard owner", "the person maintaining the graphs"),
    ("security", "date", "certificate expiry time", "the certificate expires at", "", ["env", "customer", "region"], "the certificate expiry time", "when our HTTPS credential lapses"),
    ("web", "word", "CDN zone name", "the CDN zone is called", "", ["region", "customer"], "the CDN zone name", "the edge-caching partition"),
    ("pipe", "number", "batch size", "batches hold", " rows", ["env", "region"], "the batch size", "the number of items per chunk"),
    ("pipe", "host", "Kafka broker host", "the Kafka broker is", "", ["env", "region"], "the Kafka broker host", "the event-streaming server"),
    ("rituals", "window", "standup slot", "standup is", "", ["team"], "the standup slot", "the daily sync window"),
    ("rituals", "name", "scrum master", "the scrum master is", "", ["team"], "the scrum master", "the person running our agile ceremonies"),
    ("vendor", "name", "vendor account manager", "our vendor account manager is", "", ["region"], "the vendor account manager", "our supplier rep"),
    ("vendor", "code", "purchase order number", "the purchase order is", "", ["site", "region", "team"], "the purchase order number", "the procurement reference"),
    ("ml", "token", "bucket key id", "the bucket key id is", "", ["env"], "the bucket key id", "the object storage access identifier"),
    ("legal", "name", "privacy contact", "privacy questions go to", "", ["region"], "the privacy contact", "the data protection lead"),
    ("infra", "host", "bastion hostname", "the bastion is", "", ["env", "region"], "the bastion hostname", "the SSH jump machine"),
    ("infra", "port", "SSH port", "SSH listens on", "", ["env"], "the SSH port", "the secure shell TCP socket number"),
    ("web", "window", "deploy freeze window", "deploys are frozen during", "", ["region", "customer"], "the deploy freeze window", "the no-shipping hours"),
    ("product", "code", "epic code", "the epic is", "", ["team"], "the epic code", "the umbrella ticket"),
    ("product", "name", "product owner", "the product owner is", "", ["team", "customer"], "the product owner", "the person deciding priorities"),
    ("ops", "channel", "incident channel", "incidents are run in", "", ["region", "team", "customer"], "the incident channel", "the outages chat room"),
    ("db", "word", "schema name", "the schema is called", "", ["customer", "env"], "the schema name", "the table grouping"),
    ("qa", "number", "retry count", "flaky tests retry", " times", ["env", "team"], "the retry count", "the number of attempts per unreliable check"),
    ("security", "word", "vault path", "secrets live under the vault path", "", ["env", "team"], "the vault path", "the credential-store prefix"),
    ("billing", "number", "spend cap in dollars", "the monthly spend cap is", " dollars", ["team", "customer"], "the spend cap in dollars", None),
    ("obs", "number", "alert threshold in ms", "the latency alert fires above", " ms", ["env", "region"], "the alert threshold in ms", None),
    ("mobile", "host", "push server host", "push notifications go through", "", ["env", "region"], "the push server host", "the phone-alerts machine"),
    ("iot", "date", "field test time", "the field test is at", "", ["site"], "the field test time", "when the outdoor trial starts"),
    ("hr", "date", "all-hands time", "the all-hands is at", "", ["site", "region"], "the all-hands time", "when the company-wide meeting starts"),
]

QUALS = {
    "env": ["staging", "QA", "perf", "demo", "sandbox", "preview", "UAT", "canary"],
    "region": ["eu-west", "us-east", "ap-south", "eu-north", "us-west", "sa-east", "ca-central", "ap-east"],
    "site": ["Lisbon", "Krakow", "Austin", "Leeds", "Osaka", "Ghent", "Turin", "Denver"],
    "team": ["payments", "search", "growth", "identity", "logistics", "messaging", "storefront", "platform"],
    "customer": ["Brightwell", "Norvane", "Kestrel Foods", "Halden", "Orbis Freight", "Tamsin Labs", "Larkspur", "Fennick"],
}


def qphrase(qtype, q):
    if qtype == "team":
        return "for the %s squad" % q
    if qtype == "customer":
        return "for %s" % q
    return "in %s" % q


# Context sentences: (sentence with {q}, L4 reference, L5 reference sharing no word with the sentence)
CTX = {
    "env": [("I'll be working in {q} for the rest of the week.", "for the environment I'm working in", "for the environment I'm on"),
            ("Ops handed me {q} to babysit this sprint.", "for the environment I'm babysitting", "for the environment in my care"),
            ("My tickets this sprint are all in {q}.", "for the environment my tickets are in", "for the environment I'm assigned to")],
    "region": [("My shift covers {q} this month.", "for the region my shift covers", "for the region assigned to me"),
               ("I've been put in charge of {q}.", "for the region I'm in charge of", "for the region that's mine to run"),
               ("I'm the regional lead for {q} until the reorg.", "for the region I lead", "for the area I'm responsible for")],
    "site": [("I'm based in {q} now.", "for the site I'm based at", "for the city where I sit"),
             ("I've relocated to the {q} office.", "for the office I relocated to", "for the city I work from"),
             ("I'm spending the quarter at our {q} site.", "for the site I'm spending the quarter at", "for the location I'm at")],
    "team": [("I've joined the {q} squad.", "for the squad I joined", "for the group I belong to"),
             ("I'm embedded with the {q} squad until spring.", "for the squad I'm embedded with", "for the group I sit with"),
             ("Starting today I work with the {q} squad.", "for the squad I work with", "for the group I'm part of")],
    "customer": [("I'm the account lead for {q} now.", "for the customer I'm account lead for", "for the client I look after"),
                 ("{q} is my main account this quarter.", "for my main account", "for the client I serve"),
                 ("I've been made the point person for {q}.", "for the customer I'm point person for", "for the client I look after")],
}

T_CTX = [
    "I'm taking over {t_entity} from Sam this sprint.",
    "I'm taking over {t_entity} now that Priya is moving teams.",
    "Heads-up that I'm taking over {t_entity} while Jonas is on leave.",
    "As of today I'm taking over {t_entity}.",
    "I'm taking over {t_entity}; Mateo handed it to me this morning.",
    "Looks like I'm taking over {t_entity} for the foreseeable future.",
]
