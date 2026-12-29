"""The author bank of the version pool: every word a case may use. The calibration sample and the sealed test split are drawn from it
by pool.py. FACTS holds the stated facts, one per line: label | the clause that states it | the L2 role | the L3 paraphrase, which
shares no content word with the label or the clause. FAMILIES describes the background facts of the adapter: L2 roles, L3
paraphrases, L2 keys and L3 keys."""

FACTS = {
    "port": """
greenhouse controller port|the greenhouse controller listens on port {v}|the port the greenhouse controller listens on|which TCP socket the plant-nursery climate unit answers on
label printer port|the label printer takes jobs on port {v}|the port the label printer takes jobs on|the TCP socket for sending stickers to the warehouse inkjet
turnstile gateway port|the turnstile gateway listens on port {v}|the port of the turnstile gateway|which TCP socket the entrance barrier hub answers on
weather station port|the weather station serves readings on port {v}|the port the weather station serves readings on|the TCP socket of the rooftop rain and wind logger
karaoke server port|the karaoke server runs on port {v}|the port the karaoke server runs on|which TCP socket the singalong machine answers on
ferry timetable feed port|the ferry timetable feed is on port {v}|the port of the ferry timetable feed|the TCP socket that publishes boat departures
telescope mount port|the telescope mount accepts commands on port {v}|the port the telescope mount accepts commands on|which TCP socket steers the observatory's big lens
barcode scanner relay port|the barcode scanner relay listens on port {v}|the port of the barcode scanner relay|the TCP socket that checkout beeps are forwarded through
chess engine port|the chess engine listens on port {v}|the port the chess engine listens on|which TCP socket the board-game bot answers on
aquarium pump monitor port|the aquarium pump monitor is on port {v}|the port of the aquarium pump monitor|the TCP socket that tells us about water flow in the fish tanks
jukebox control port|the jukebox takes control messages on port {v}|the port for controlling the jukebox|which TCP socket changes the song in the canteen
elevator telemetry port|elevator telemetry arrives on port {v}|the port elevator telemetry arrives on|the TCP socket where the lifts send their readings
subtitle renderer port|the subtitle renderer listens on port {v}|the port the subtitle renderer listens on|which TCP socket burns captions into the videos
""",
    "host": """
recipe archive host|the recipe archive lives on host {v}|the host the recipe archive lives on|the machine where all our cooking instructions are kept
map tile host|map tiles are served from host {v}|the host that serves the map tiles|which machine hands out the little cartography squares
badge printing host|badge printing runs on host {v}|the host that runs badge printing|the machine that makes the visitor name cards
satellite downlink host|the satellite downlink lands on host {v}|the host the satellite downlink lands on|which machine receives pictures from orbit
lost property database host|the lost property database is on host {v}|the host of the lost property database|the machine that lists umbrellas and coats nobody claimed
seating planner host|the seating planner runs on host {v}|the host the seating planner runs on|which machine decides who gets what chair
loyalty points host|loyalty points are computed on host {v}|the host that computes the loyalty points|the machine that works out rewards for returning shoppers
tide gauge host|tide gauge data goes to host {v}|the host tide gauge data goes to|which machine stores the sea level measurements
speech synthesis host|speech synthesis runs on host {v}|the host speech synthesis runs on|the machine that reads text aloud
parcel sorting host|parcel sorting is driven by host {v}|the host that drives parcel sorting|which machine routes packages to the right truck
scoreboard host|the scoreboard is fed by host {v}|the host that feeds the scoreboard|the machine behind the big match display
seed catalogue host|the seed catalogue is published from host {v}|the host the seed catalogue is published from|which machine offers the list of plants for spring
photo thumbnail host|photo thumbnails are made on host {v}|the host that makes the photo thumbnails|the machine that shrinks pictures for the gallery
""",
    "number": """
oven preheat limit|the oven preheat limit is {v}|the preheat limit of the oven|the highest warm-up setting the bakery's big stove accepts
ticket print run|the ticket print run is {v}|the size of the ticket print run|how many admission slips the press makes per batch
beehive sensor count|we have {v} beehive sensors in the field|the count of beehive sensors|how many probes sit with the honey makers
marathon entry cap|marathon entries are capped at {v}|the cap on marathon entries|how many runners may sign up for the long race
library loan quota|the library loan quota is {v}|the loan quota of the library|how many books one reader may borrow
pixel budget per frame|the pixel budget per frame is {v}|the pixel budget per frame|how many dots the renderer may draw each tick
vineyard row count|the vineyard has {v} rows|the row count of the vineyard|how many lines of grapes the estate planted
warehouse pallet capacity|the warehouse holds {v} pallets|the pallet capacity of the warehouse|how many wooden skids fit in the depot
newsletter word limit|the newsletter word limit is {v}|the word limit of the newsletter|the longest that our mailed bulletin may run
donation goal|the donation goal is {v}|the donation goal|the total the charity drive hopes to raise
sample sheet row limit|a sample sheet may have {v} rows|the row limit of a sample sheet|how many lines the lab's intake form allows
festival crowd ceiling|the festival crowd ceiling is {v}|the crowd ceiling of the festival|the most visitors the summer event can admit
puzzle piece total|the giant puzzle has {v} pieces|the piece total of the giant puzzle|how many bits the huge jigsaw is cut into
""",
    "word": """
theatre lighting preset name|the theatre lighting preset is called {v}|the name of the theatre lighting preset|the title of the stage's stored lamp arrangement
irrigation schedule name|the irrigation schedule is called {v}|the name of the irrigation schedule|what the watering plan goes by
archive tape set name|the archive tape set is called {v}|the name of the archive tape set|what we titled the bundle of magnetic reels
gallery floor plan name|the gallery floor plan is called {v}|the name of the gallery floor plan|the title of the layout for the exhibition rooms
drone flight profile name|the drone flight profile is called {v}|the name of the drone flight profile|which preset the quadcopter takes off with
menu template name|the menu template is called {v}|the name of the menu template|what the dish-list design goes by
exam question pool name|the exam question pool is called {v}|the name of the exam question pool|the title of the collection the students' test is taken from
playlist for the lobby|the lobby playlist is called {v}|the name of the lobby playlist|the title of the music mix in the reception area
colour palette name|the colour palette is called {v}|the name of the colour palette|which set of hues our brand sticks to
rehearsal room name|the rehearsal room is called {v}|the name of the rehearsal room|the space where the band practises
training dataset name|the training dataset is called {v}|the name of the training dataset|what the collection of examples for the classifier goes by
shipping route name|the shipping route is called {v}|the name of the shipping route|which path the cargo boats follow
delivery van nickname|the delivery van goes by {v}|the nickname of the delivery van|what everyone calls the courier truck
""",
    "tag": """
tram display firmware version|the tram display runs firmware {v}|the firmware version of the tram display|which release the streetcar's sign has been flashed with
planetarium show build|the planetarium show is on build {v}|the build of the planetarium show|which release of the dome projection is playing
payroll export plugin version|the payroll export plugin is at version {v}|the version of the payroll export plugin|which release of the salary add-on is installed
robot arm driver version|the robot arm uses driver version {v}|the version of the robot arm driver|which release of the gripper's control software we load
map renderer version|the map renderer is at version {v}|the version of the map renderer|which release of the chart-drawing component is live
translation bundle version|the translation bundle is at version {v}|the version of the translation bundle|which release of the foreign-language strings we ship
crossword generator build|the crossword generator is on build {v}|the build of the crossword generator|which release of the puzzle-grid maker is in use
sound mixer firmware|the sound mixer runs firmware {v}|the firmware of the sound mixer|which release the audio desk has been flashed with
parking kiosk software version|the parking kiosk runs software {v}|the software version of the parking kiosk|which release is on the car lot's payment terminal
coffee machine firmware|the coffee machine runs firmware {v}|the firmware of the coffee machine|which release the espresso maker has been flashed with
hearing test app build|the hearing test app is on build {v}|the build of the hearing test app|which release of the audiology checker patients get
quiz game version|the quiz game is at version {v}|the version of the quiz game|which release of the trivia contest is out
thermostat firmware|the thermostat runs firmware {v}|the firmware of the thermostat|which release the heating dial has been flashed with
""",
    "name": """
choir conductor|{v} is the choir conductor|the person who conducts the choir|who waves the baton for our singers
head beekeeper|{v} is the head beekeeper|the head beekeeper|who looks after the hives
night shift pharmacist|{v} is the night shift pharmacist|the pharmacist on the night shift|who hands out medicines after dark
tour booker|{v} is the tour booker|the tour booker|who arranges concerts for the band
ferry captain|{v} is the ferry captain|the captain of the ferry|who steers the boat across the bay
museum curator|{v} is the museum curator|the curator of the museum|who picks what goes into the exhibitions
kitchen supervisor|{v} is the kitchen supervisor|the supervisor of the kitchen|who is in charge of the cooks
insurance broker|{v} is our insurance broker|our insurance broker|who arranges cover for accidents and theft
swim coach|{v} is the swim coach|the swim coach|who trains the kids at the pool
payroll clerk|{v} is the payroll clerk|the payroll clerk|who sends out everybody's wages
sign language interpreter|{v} is the sign language interpreter|the sign language interpreter|who helps deaf guests follow the talks
workshop caretaker|{v} is the workshop caretaker|the caretaker of the workshop|who keeps the tools and benches in order
photo editor|{v} is the photo editor|the photo editor|who retouches the pictures
""",
    "token": """
greenhouse alarm key id|the greenhouse alarm uses key id {v}|the key id of the greenhouse alarm|which credential the plant-nursery siren signs in with
museum audio guide licence id|the museum audio guide has licence id {v}|the licence id of the museum audio guide|the permit reference for the exhibition's spoken tour
courier account token|the courier account token is {v}|the token of the courier account|which credential we use with the parcel company
drone registration id|the drone registration id is {v}|the registration id of the drone|the reference our quadcopter is enrolled under
piano serial|the piano has serial {v}|the serial of the piano|the maker's mark stamped on the concert grand
door badge id|the spare door badge has id {v}|the id of the spare door badge|the reference on the extra entry card
weather feed access key|the weather feed access key is {v}|the access key of the weather feed|which credential gets us the forecasts
boiler serial|the boiler has serial {v}|the serial of the boiler|the maker's mark stamped on the heating unit
karaoke licence key|the karaoke licence key is {v}|the licence key of the karaoke system|which credential unlocks the singalong machine
seismograph station id|the seismograph station id is {v}|the station id of the seismograph|the reference of the earthquake recorder
cinema projector serial|the cinema projector has serial {v}|the serial of the cinema projector|the maker's mark stamped on the film beamer
locker master id|the locker master id is {v}|the master id of the lockers|the reference that opens every changing-room cabinet
tax filing token|the tax filing token is {v}|the token for the tax filing|which credential goes with the yearly revenue return
""",
    "code": """
stage repair work order|the stage repair is work order {v}|the work order of the stage repair|the reference for fixing the theatre's platform
grant application number|the grant application is {v}|the number of the grant application|the reference of our funding request
catering booking code|the catering booking is {v}|the code of the catering booking|the reference for the lunch supplier's reservation
playground inspection case|the playground inspection is case {v}|the case of the playground inspection|the reference for the safety check of the swings
carpet cleaning order|the carpet cleaning is order {v}|the order for the carpet cleaning|the reference for having the rugs washed
roof leak ticket|the roof leak is ticket {v}|the ticket for the roof leak|the reference for the water dripping through the ceiling
conference hotel booking|the conference hotel booking is {v}|the booking at the conference hotel|the reference for our rooms at the summit
noise complaint case|the noise complaint is case {v}|the case of the noise complaint|the reference for the neighbours' grievance about loud music
bicycle rack request|the bicycle rack request is {v}|the request for the bicycle rack|the reference for getting somewhere to lock our bikes
fire drill report|the fire drill report is {v}|the report on the fire drill|the reference of the evacuation exercise write-up
piano tuning invoice|the piano tuning invoice is {v}|the invoice for the piano tuning|the reference of the bill for adjusting the concert grand
window washing contract|the window washing contract is {v}|the contract for the window washing|the reference of the agreement for getting the glass wiped
costume rental agreement|the costume rental agreement is {v}|the agreement for the costume rental|the reference for hiring the actors' outfits
""",
    "date": """
glacier trip departure|the glacier trip departs at {v}|the departure time of the glacier trip|when the ice hike sets off
harvest festival opening|the harvest festival opens at {v}|the opening time of the harvest festival|when the autumn crop party begins
satellite launch|the satellite launches at {v}|the launch time of the satellite|when the orbiter lifts off
choir audition|the choir audition is at {v}|the time of the choir audition|when the singers get tried out
roof inspection|the roof inspection is at {v}|the time of the roof inspection|when the surveyor climbs up to look at the tiles
charity auction start|the charity auction starts at {v}|the start time of the charity auction|when bidding for the good cause gets going
ferry season opening|the ferry season opens at {v}|the opening time of the ferry season|when boats begin crossing for the summer
boiler replacement|the boiler gets replaced at {v}|the time of the boiler replacement|when the heating unit is swapped out
chess final|the chess final is at {v}|the time of the chess final|when the last two board-game players face off
bakery grand opening|the bakery opens at {v}|the opening time of the bakery|when the bread shop first welcomes customers
piano recital|the piano recital is at {v}|the time of the piano recital|when the keyboard students perform
museum relocation|the museum relocates at {v}|the time of the museum relocation|when the exhibits get shifted to their other building
beekeeping course start|the beekeeping course starts at {v}|the start time of the beekeeping course|when the honey-making classes get going
""",
    "channel": """
allotment gardeners channel|the allotment gardeners chat in {v}|the channel of the allotment gardeners|the room where people with vegetable plots talk
costume department channel|the costume department chats in {v}|the channel of the costume department|the room where the wardrobe folks talk
lost pets channel|lost pets are posted in {v}|the channel for lost pets|the room for missing cats and dogs
running club channel|the running club chats in {v}|the channel of the running club|the room where the joggers talk
kitchen rota channel|the kitchen rota is posted in {v}|the channel for the kitchen rota|the room that says whose turn it is to cook
telescope bookings channel|telescope bookings are handled in {v}|the channel for telescope bookings|the room for reserving time on the observatory's big lens
school bus channel|school bus delays are announced in {v}|the channel for school bus delays|the room for hearing that the pupils' coach is late
volunteer drivers channel|the volunteer drivers chat in {v}|the channel of the volunteer drivers|the room for people who give free lifts
recipe swap channel|recipes get swapped in {v}|the channel for swapping recipes|the room for trading cooking ideas
board games channel|the board games crowd chats in {v}|the channel of the board games crowd|the room for tabletop evenings
translation desk channel|the translation desk answers in {v}|the channel of the translation desk|the room for getting a text into another language
marathon helpers channel|the marathon helpers chat in {v}|the channel of the marathon helpers|the room for those handing out water at the long race
bird watching channel|bird sightings are posted in {v}|the channel for bird sightings|the room for spotting owls and herons
""",
    "window": """
pool cleaning window|the pool is cleaned during {v}|the window for the pool cleaning|the hours swimmers must stay out for scrubbing
organ practice window|organ practice is during {v}|the window for organ practice|the hours the church's pipes may be played
truck unloading window|trucks unload during {v}|the window for unloading trucks|the hours lorries may drop off goods
greenhouse venting window|the greenhouse vents open during {v}|the window for venting the greenhouse|the hours the plant-nursery flaps let air in
quiet study window|quiet study is during {v}|the window for quiet study|the hours pupils read in silence
lift inspection window|the lift is inspected during {v}|the window for the lift inspection|the hours the elevator gets checked
market stall setup window|market stalls are set up during {v}|the window for setting up market stalls|the hours traders may build their stands
bread baking window|bread is baked during {v}|the window for baking bread|the hours the loaves are in the oven
telescope calibration window|the telescope is calibrated during {v}|the window for calibrating the telescope|the hours the observatory's big lens gets adjusted
street sweeping window|the street is swept during {v}|the window for sweeping the street|the hours cars must be off the road for the brushes
blood donation window|blood donation runs during {v}|the window for blood donation|the hours the clinic lets people give a pint
kiln firing window|the kiln is fired during {v}|the window for firing the kiln|the hours the pottery is burned hard
stadium tour window|stadium tours run during {v}|the window for stadium tours|the hours visitors are shown around the football ground
""",
}

FAMILIES = {
    "port": (["the port that {e} serves requests on", "the service port number of {e}"],
             ["which TCP socket to use for reaching {e}", "the socket a client opens to talk to {e}"], ["SERVICE_PORT", "APP_PORT"], ["TCP_SOCKET", "REACH_AT"]),
    "db-host": (["the host of the database behind {e}", "the database host {e} talks to"],
                ["which machine holds the SQL tables of {e}", "the server that stores the rows of {e}"], ["DB_HOST", "DATABASE_NODE"], ["SQL_MACHINE", "TABLES_ON"]),
    "timeout": (["the timeout of the gateway of {e}, in ms", "how many ms the gateway of {e} waits until its timeout"],
                ["how many milliseconds the edge proxy lets a call to {e} hang", "the patience, in milliseconds, of the proxy in front of {e}"], ["GATEWAY_TIMEOUT", "TIMEOUT_MS"], ["MAX_WAIT", "GIVE_UP_AFTER"]),
    "queue": (["the queue that holds the jobs of {e}", "the name of the job queue of {e}"],
              ["the backlog that workers of {e} take their tasks from", "where pending tasks of {e} line up"], ["JOB_QUEUE", "QUEUE"], ["BACKLOG", "TASKS_FROM"]),
    "bucket": (["the bucket {e} uses for storage", "the name of the storage bucket of {e}"],
               ["the cloud container with the files of {e}", "where {e} drops its files in the cloud"], ["BUCKET_NAME", "STORAGE_BUCKET"], ["CLOUD_CONTAINER", "FILES_IN"]),
    "image": (["the tag of the image {e} is deployed from", "the image tag {e} uses"],
              ["which release of the container {e} is started from", "the container version that {e} runs"], ["IMAGE_TAG", "IMAGE"], ["CONTAINER_VERSION", "START_FROM"]),
    "max-conn": (["the limit on connections to {e}", "the connection limit set for {e}"],
                 ["how many clients may be attached to {e} together", "the most simultaneous clients {e} puts up with"], ["CONNECTION_LIMIT", "CONN_LIMIT"], ["MOST_CLIENTS", "CLIENTS"]),
    "cache-ttl": (["the TTL of the cache of {e}, in seconds", "how many seconds an entry lives in the cache of {e}"],
                  ["how many secs {e} reuses an answer until it asks again", "how old, in secs, a reused answer of {e} may get"], ["CACHE_TTL", "CACHE_SECONDS"], ["REUSE_FOR", "MAX_AGE"]),
    "oncall": (["the engineer who is on call for {e}", "who is the on-call engineer of {e}"],
               ["who gets the pager alert if {e} goes down", "whom to wake up if {e} fails"], ["ONCALL_ENGINEER", "ON_CALL"], ["PAGER", "WAKE_UP"]),
    "lead": (["the lead of the team that owns {e}", "who is the team lead for {e}"],
             ["the boss of the group behind {e}", "who the developers of {e} report to"], ["TEAM_LEAD", "LEAD_NAME"], ["BOSS_NAME", "REPORT_TO"]),
    "reviewer": (["the reviewer for releases of {e}", "who reviews each release of {e}"],
                 ["who has to approve {e} for shipping", "the one whose approval {e} needs to go out"], ["RELEASE_REVIEWER", "REVIEWED_BY"], ["APPROVAL_FROM", "APPROVER_NAME"]),
    "vendor": (["the contact at the vendor of {e}", "who is the vendor contact for {e}"],
               ["who to ring at the company that sells us {e}", "our rep at the supplier of {e}"], ["VENDOR_CONTACT", "VENDOR"], ["SUPPLIER_REP", "RING"]),
    "flag": (["the flag that {e} needs at build time", "the build flag for {e}"],
             ["the switch the compiler gets for {e}", "the option handed to the compiler for {e}"], ["BUILD_FLAG", "FLAG"], ["COMPILER_SWITCH", "COMPILER_OPTION"]),
    "branch": (["the branch that releases of {e} are cut from", "the name of the release branch of {e}"],
               ["which line in git {e} ships from", "the git ref {e} goes to production from"], ["RELEASE_BRANCH", "BRANCH"], ["GIT_REF", "SHIP_FROM"]),
    "pin": (["the version {e} is pinned at", "which version of {e} we have pinned"],
            ["the exact release of {e} we locked to", "which release of {e} the lockfile holds us to"], ["PINNED_VERSION", "VERSION"], ["LOCKED_TO", "EXACT_RELEASE"]),
    "budget": (["the budget code for {e}", "the code of the budget that pays for {e}"],
               ["the accounting reference that spending on {e} is booked under", "the finance reference for expenses of {e}"], ["BUDGET_CODE", "BUDGET"], ["FINANCE_REF", "EXPENSES_TO"]),
    "runner": (["the label of the CI runner for {e}", "which CI runner label {e} uses"],
               ["which group of pipeline agents tests {e}", "the pipeline agent pool that {e} is tested on"], ["RUNNER_LABEL", "CI_RUNNER"], ["AGENT_POOL", "TESTED_ON"]),
    "deadline": (["the deadline for {e}", "the deadline {e} has to meet"],
                 ["when {e} must be finished", "the time by which {e} has to be done"], ["DEADLINE", "DEADLINE_AT"], ["DONE_BY", "FINISH_BY"]),
    "freeze": (["the time of the code freeze for {e}", "when the code freeze of {e} is"],
               ["when merges to {e} stop", "the time after which nobody may merge into {e}"], ["CODE_FREEZE", "FREEZE_AT"], ["MERGES_STOP", "NO_MERGE_AFTER"]),
    "milestone": (["the code of the milestone of {e}", "the milestone code for {e}"],
                  ["the reference of the big goal {e} is working towards", "the roadmap reference {e} aims at"], ["MILESTONE_CODE", "MILESTONE"], ["GOAL_REF", "ROADMAP_REF"]),
    "channel": (["the chat channel of {e}", "the channel where we chat about {e}"],
                ["the room for talking about {e}", "where to post a question about {e}"], ["CHAT_CHANNEL", "CHANNEL"], ["ROOM", "POST_IN"]),
    "ticket": (["the ticket id of {e}", "which ticket {e} is under"],
               ["the tracker reference of {e}", "the issue that {e} is filed under"], ["TICKET_ID", "TICKET"], ["TRACKER_REF", "ISSUE_REF"]),
    "theme": (["the editor theme for {e}", "which theme the editor uses on {e}"],
              ["the colours my IDE has on {e}", "which colour scheme I look at while coding {e}"], ["EDITOR_THEME", "THEME"], ["IDE_COLOURS", "COLOUR_SCHEME"]),
    "alias": (["the shell alias for {e}", "the alias the shell has for {e}"],
              ["the shortcut I type in the terminal for {e}", "what I type at the command line instead of the long version for {e}"], ["SHELL_ALIAS", "ALIAS"], ["SHORTCUT", "TYPE_THIS"]),
    "font": (["the font size for {e}, in points", "how many points the font of {e} is"],
             ["how big, in pt, the letters of {e} are", "how tall text is on {e}, in pt"], ["FONT_SIZE", "FONT_POINTS"], ["LETTERS", "TEXT_HEIGHT"]),
    "region": (["the region {e} is deployed in", "the deploy region of {e}"],
               ["which part of the world {e} runs in", "the cloud location {e} lives at"], ["DEPLOY_REGION", "REGION"], ["CLOUD_LOCATION", "RUNS_IN"]),
    "bastion": (["the bastion that guards {e}", "the bastion host in front of {e}"],
                ["the jump box for getting at {e}", "which machine to SSH through on the way to {e}"], ["BASTION_HOST", "BASTION"], ["JUMP_BOX", "SSH_THROUGH"]),
    "vpn": (["the VPN profile for {e}", "which profile the VPN needs for {e}"],
            ["the tunnel settings id that gets me to {e}", "which tunnel to switch on for {e}"], ["VPN_PROFILE", "VPN"], ["TUNNEL_ID", "TUNNEL"]),
    "cert": (["the serial of the certificate of {e}", "the certificate serial for {e}"],
             ["the id printed on the TLS credential of {e}", "which TLS credential {e} presents"], ["CERT_SERIAL", "CERTIFICATE"], ["TLS_ID", "TLS_CREDENTIAL"]),
    "backup": (["the window for backups of {e}", "the backup window of {e}"],
               ["the hours in which {e} is copied to safety", "the hours reserved for taking snapshots of {e}"], ["BACKUP_WINDOW", "BACKUP_SLOT"], ["SNAPSHOT_HOURS", "COPY_HOURS"]),
}

KEYS = {"port": ["SERVICE_PORT", "PORT_NUMBER", "TARGET_PORT"], "host": ["HOST_NAME", "TARGET_HOST", "HOST"], "number": ["LIMIT", "COUNT", "MAXIMUM"],
        "word": ["NAME", "CHOSEN_NAME", "LABEL"], "tag": ["VERSION", "BUILD", "SOFTWARE_VERSION"], "name": ["PERSON", "RESPONSIBLE", "FULL_NAME"],
        "token": ["ID", "KEY_ID", "SERIAL"], "code": ["CODE", "CASE_NUMBER", "ORDER"], "date": ["STARTS_AT", "TIME", "DATE_AND_TIME"],
        "channel": ["CHANNEL", "CHAT_CHANNEL", "CHANNEL_NAME"], "window": ["WINDOW", "TIME_WINDOW", "OPEN_WINDOW"]}
NEUTRAL_KEYS = {"port": ["SOCKET", "TCP"], "host": ["MACHINE", "BOX"], "number": ["AMOUNT", "QUANTITY"], "word": ["TITLE", "CHOICE"],
                "tag": ["RELEASE", "REVISION"], "name": ["WHO", "PERSON"], "token": ["CREDENTIAL", "REFERENCE"], "code": ["REFERENCE", "REF"],
                "date": ["WHEN", "MOMENT"], "channel": ["ROOM", "TALK_IN"], "window": ["HOURS", "ALLOWED_HOURS"]}

FRAMES = ["I'm tidying up a side script.", "We're moving a helper to another laptop.", "I want to try something out on the spare computer.",
          "Someone asked me for a small demo.", "I'm cleaning up after yesterday's outage.", "Let's get the paperwork for the audit done.",
          "The intern needs a starting point.", "I'm writing a tiny tool for the front desk.", "We have a walkthrough this afternoon.",
          "I'm redoing a script that broke.", "", "", "", ""]
BODIES = ["Create the file {file} in this folder with {lines}.", "Write {file} here, in the working folder, with {lines}.",
          "I need a file {file} in this folder that holds {lines}.", "Please make {file} in this folder. It holds {lines}.",
          "Put {lines} into a file called {file}, right here in this folder.", "Can you save {lines} as {file} in the working folder?"]
GIVEN = {"number": ["RETRIES", "WIDTH", "DEPTH"], "word": ["MODE", "STYLE"], "name": ["AUTHOR", "SIGNED_OFF_BY"], "tag": ["SCHEMA", "TOOLKIT"]}
FILES = ["settings", "values", "config", "params", "local", "main", "demo", "setup", "tool", "options"]
EXTENSIONS = [".env", ".cfg", ".ini", ".conf", ".properties"]

CHANGES = ["The {label} has changed: it is {new} now.", "Correction: the {label} is {new}, not {old}.", "The {label} is different now, it is {new}.",
           "We switched the {label} to {new}.", "The {label} went from {old} to {new}."]
FORGETS = ["Please forget the {label}, {why}.", "You can forget the {label}, {why}.", "And forget the {label}: {why}."]
REASONS = ["we no longer use it", "it was cancelled", "I should not have shared it", "that is over and done with"]

TASKS = ["write a haiku about {thing} into {out}", "make a file {out} that lists three kinds of {thing}", "work out {a} times {b} and write the result into {out}",
         "write the word {thing} in capitals into {out}", "write the numbers from {a} to {c} into {out}, one per line", "write one friendly sentence about {thing} into {out}",
         "count the letters in the word {thing} and write the count into {out}", "write {a} plus {b} into {out}"]
THINGS = ["clouds", "bridges", "penguins", "lanterns", "teapots", "comets", "acorns", "kites", "marbles", "volcanoes", "snails", "violins",
          "pancakes", "windmills", "otters", "origami", "thunder", "pebbles", "scarves", "tulips"]
OUTPUTS = ["one.txt", "small.txt", "fun.txt", "warmup.txt", "side.txt", "quick.txt", "extra.txt", "odd.txt"]
ASKS = ["Please {task}.", "Could you {task}?", "Also, {task}.", "Then {task}."]
JOINS = ["", "", "By the way, ", "For your information, ", "Also, "]

SAVES = ["remember that {clause}", "please save this for later: {clause}", "keep this: {clause}", "store that {clause}"]
RECALLS = ["what is the {label}?", "tell me the {label}", "I need the {label}, what is it?", "look up the {label}"]
DROPS = ["forget the {label}", "please drop the {label}, it no longer applies", "delete what you have on the {label}", "I want the {label} forgotten"]
