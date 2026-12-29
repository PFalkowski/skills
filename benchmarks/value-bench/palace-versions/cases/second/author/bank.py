"""The stated facts of the second pool, in the columns of the first bank (../../author/bank.py): label | the clause that states it |
the L2 role | the L3 paraphrase. Line n of a kind is the twin of line n there: the same sentence shape about another subject. Every
other wording of a case comes from the first bank."""

FACTS = {
    "port": """
hydrofoil simulator port|the hydrofoil simulator listens on port {v}|the port the hydrofoil simulator listens on|which TCP socket the wave-skimming vessel trainer answers on
envelope folder port|the envelope folder takes jobs on port {v}|the port the envelope folder takes jobs on|the TCP socket for sending letters to the mailroom creaser
incubator hub port|the incubator hub listens on port {v}|the port of the incubator hub|which TCP socket the chick hatching cabinet answers on
radar buoy port|the radar buoy serves readings on port {v}|the port the radar buoy serves readings on|the TCP socket of the floating ship and plane detector
pinball cabinet port|the pinball cabinet runs on port {v}|the port the pinball cabinet runs on|which TCP socket the flipper arcade answers on
avalanche bulletin stream port|the avalanche bulletin stream is on port {v}|the port of the avalanche bulletin stream|the TCP socket that publishes snow danger
crane winch port|the crane winch accepts commands on port {v}|the port the crane winch accepts commands on|which TCP socket moves the dockyard's big hook
pager message bridge port|the pager message bridge listens on port {v}|the port of the pager message bridge|the TCP socket that doctors' beeps are forwarded through
sudoku solver port|the sudoku solver listens on port {v}|the port the sudoku solver listens on|which TCP socket the number-grid bot answers on
terrarium humidity probe port|the terrarium humidity probe is on port {v}|the port of the terrarium humidity probe|the TCP socket that tells us about air moisture in the lizard tanks
fountain control port|the fountain takes control messages on port {v}|the port for controlling the fountain|which TCP socket changes the jets in the courtyard
glider altitude port|glider altitude arrives on port {v}|the port glider altitude arrives on|the TCP socket where the sailplanes send their height
watermark stamper port|the watermark stamper listens on port {v}|the port the watermark stamper listens on|which TCP socket burns logos into the pictures
""",
    "host": """
sermon repository host|the sermon repository lives on host {v}|the host the sermon repository lives on|the machine where all our pulpit talks are kept
knitting pattern host|knitting patterns are served from host {v}|the host that serves the knitting patterns|which machine hands out the little wool diagrams
fingerprint matching host|fingerprint matching runs on host {v}|the host that runs fingerprint matching|the machine that compares the suspects' thumb marks
sonar echo host|the sonar echo lands on host {v}|the host the sonar echo lands on|which machine receives pings from underwater
fossil specimen registry host|the fossil specimen registry is on host {v}|the host of the fossil specimen registry|the machine that lists bones and shells diggers found
lottery picker host|the lottery picker runs on host {v}|the host the lottery picker runs on|which machine decides who gets what prize
carbon credits host|carbon credits are computed on host {v}|the host that computes the carbon credits|the machine that works out allowances for polluting factories
pollen trap host|pollen trap data goes to host {v}|the host pollen trap data goes to|which machine stores the hay fever measurements
handwriting recognition host|handwriting recognition runs on host {v}|the host handwriting recognition runs on|the machine that deciphers pen scribbles
luggage weighing host|luggage weighing is driven by host {v}|the host that drives luggage weighing|which machine checks suitcases for the right heaviness
teleprompter host|the teleprompter is fed by host {v}|the host that feeds the teleprompter|the machine behind the big speech screen
podcast transcript host|the podcast transcript is published from host {v}|the host the podcast transcript is published from|which machine offers the written version of radio chats
cartoon storyboard host|cartoon storyboards are made on host {v}|the host that makes the cartoon storyboards|the machine that sketches panels for the animation
""",
    "number": """
sauna steam limit|the sauna steam limit is {v}|the steam limit of the sauna|the highest mist setting the spa's hot cabin accepts
candle mould batch|the candle mould batch is {v}|the size of the candle mould batch|how many wax sticks the press makes per go
bat detector count|we have {v} bat detectors in the forest|the count of bat detectors|how many microphones sit with the flying mammals
triathlon signup cap|triathlon signups are capped at {v}|the cap on triathlon signups|how many athletes may enrol for the three-part race
orchard picking quota|the orchard picking quota is {v}|the picking quota of the orchard|how many apples one visitor may gather
polygon allowance per scene|the polygon allowance per scene is {v}|the polygon allowance per scene|how many triangles the artist may place each shot
lighthouse step count|the lighthouse has {v} steps|the step count of the lighthouse|how many stairs of stone the keeper climbs
silo sack capacity|the silo holds {v} sacks|the sack capacity of the silo|how many grain bags fit in the tower
brochure page limit|the brochure page limit is {v}|the page limit of the brochure|the longest that our folded leaflet may run
subscriber target|the subscriber target is {v}|the subscriber target|the total the magazine team hopes to reach
quilt panel patch limit|a quilt panel may have {v} patches|the patch limit of a quilt panel|how many squares the sewing circle's blanket allows
cathedral visitor ceiling|the cathedral visitor ceiling is {v}|the visitor ceiling of the cathedral|the most tourists the big church can admit
mural stone total|the ancient mural has {v} stones|the stone total of the ancient mural|how many pebbles the old wall picture is made of
""",
    "word": """
perfume scent blend name|the perfume scent blend is called {v}|the name of the perfume scent blend|the title of the cosmetician's secret fragrance mixture
immunisation push name|the immunisation push is called {v}|the name of the immunisation push|what the jab drive goes by
antique coin collection name|the antique coin collection is called {v}|the name of the antique coin collection|what we titled the bundle of old money
embroidery thread chart name|the embroidery thread chart is called {v}|the name of the embroidery thread chart|the title of the layout for the needlework stitches
treadmill workout programme name|the treadmill workout programme is called {v}|the name of the treadmill workout programme|which preset the jogging belt begins with
invitation layout name|the invitation layout is called {v}|the name of the invitation layout|what the party-card design goes by
spelling contest list name|the spelling contest list is called {v}|the name of the spelling contest list|the title of the collection the letter-by-letter round is taken from
slideshow for the foyer|the foyer slideshow is called {v}|the name of the foyer slideshow|the title of the picture loop in the entrance area
typeface family name|the typeface family is called {v}|the name of the typeface family|which set of letters our brand sticks to
meditation chamber name|the meditation chamber is called {v}|the name of the meditation chamber|the space where the yogis relax
benchmark corpus name|the benchmark corpus is called {v}|the name of the benchmark corpus|what the body of texts for the comparison goes by
cycling trail name|the cycling trail is called {v}|the name of the cycling trail|which path the pedal riders follow
snow plough nickname|the snow plough goes by {v}|the nickname of the snow plough|what everyone calls the road clearer
""",
    "tag": """
wheelchair ramp firmware version|the wheelchair ramp runs firmware {v}|the firmware version of the wheelchair ramp|which release the folding slope has been flashed with
dinosaur exhibit build|the dinosaur exhibit is on build {v}|the build of the dinosaur exhibit|which release of the T-rex animation is playing
inventory import addon version|the inventory import addon is at version {v}|the version of the inventory import addon|which release of the stock-loading extension is installed
laser cutter driver version|the laser cutter uses driver version {v}|the version of the laser cutter driver|which release of the beam's control software we load
resume parser version|the resume parser is at version {v}|the version of the resume parser|which release of the CV-reading component is live
emoji pack version|the emoji pack is at version {v}|the version of the emoji pack|which release of the tiny-smiley images we ship
labyrinth maker build|the labyrinth maker is on build {v}|the build of the labyrinth maker|which release of the maze-drawing tool is in use
disco strobe firmware|the disco strobe runs firmware {v}|the firmware of the disco strobe|which release the party blinker has been flashed with
voting booth software version|the voting booth runs software {v}|the software version of the voting booth|which release is on the polling place's ballot terminal
blender motor firmware|the blender motor runs firmware {v}|the firmware of the blender motor|which release the smoothie maker has been flashed with
eyesight checkup tool build|the eyesight checkup tool is on build {v}|the build of the eyesight checkup tool|which release of the vision exam patients get
flashcard deck version|the flashcard deck is at version {v}|the version of the flashcard deck|which release of the vocabulary trainer is out
doorbell firmware|the doorbell runs firmware {v}|the firmware of the doorbell|which release the entrance chime has been flashed with
""",
    "name": """
audiobook narrator|{v} is the audiobook narrator|the person who narrates the audiobook|who reads the novel for our listeners
chief gamekeeper|{v} is the chief gamekeeper|the chief gamekeeper|who looks after the deer
weekend duty veterinarian|{v} is the weekend duty veterinarian|the veterinarian on the weekend duty|who treats sick animals on Saturdays
wedding florist|{v} is the wedding florist|the wedding florist|who arranges bouquets for the bride
balloon pilot|{v} is the balloon pilot|the pilot of the balloon|who steers the basket across the sky
bookshop owner|{v} is the bookshop owner|the owner of the bookshop|who picks what goes onto the shelves
laundry manager|{v} is the laundry manager|the manager of the laundry|who is in charge of the washers
travel agent|{v} is our travel agent|our travel agent|who arranges flights for holidays and fairs
judo instructor|{v} is the judo instructor|the judo instructor|who trains the kids on the mat
stationery buyer|{v} is the stationery buyer|the stationery buyer|who brings in everybody's pens
first aid responder|{v} is the first aid responder|the first aid responder|who helps injured guests until the ambulance
laboratory technician|{v} is the laboratory technician|the technician of the laboratory|who keeps the flasks and burners in order
portrait painter|{v} is the portrait painter|the portrait painter|who draws our faces
""",
    "token": """
submarine beacon key id|the submarine beacon uses key id {v}|the key id of the submarine beacon|which credential the deep-sea transmitter signs in with
castle torchlight walk licence id|the castle torchlight walk has licence id {v}|the licence id of the castle torchlight walk|the permit reference for the fortress's evening stroll
newspaper paywall token|the newspaper paywall token is {v}|the token of the newspaper paywall|which credential we use with the daily press
sailboat enrolment id|the sailboat enrolment id is {v}|the enrolment id of the sailboat|the reference our yacht is listed under
accordion serial|the accordion has serial {v}|the serial of the accordion|the maker's mark stamped on the folk squeezebox
garage remote id|the spare garage remote has id {v}|the id of the spare garage remote|the reference on the extra gate clicker
traffic camera access key|the traffic camera access key is {v}|the access key of the traffic camera|which credential gets us the road pictures
forklift serial|the forklift has serial {v}|the serial of the forklift|the maker's mark stamped on the pallet mover
solitaire licence key|the solitaire licence key is {v}|the licence key of the solitaire program|which credential unlocks the patience cards
hydrophone site id|the hydrophone site id is {v}|the site id of the hydrophone|the reference of the underwater microphone
hospital ventilator serial|the hospital ventilator has serial {v}|the serial of the hospital ventilator|the maker's mark stamped on the breathing aid
mailbox master id|the mailbox master id is {v}|the master id of the mailboxes|the reference that opens every letter-slot flap
patent renewal token|the patent renewal token is {v}|the token for the patent renewal|which credential goes with the invention's yearly extension
""",
    "code": """
bridge painting work order|the bridge painting is work order {v}|the work order of the bridge painting|the reference for coating the river's crossing
visa petition number|the visa petition is {v}|the number of the visa petition|the reference of our embassy request
marquee reservation code|the marquee reservation is {v}|the code of the marquee reservation|the reference for the tent supplier's hold
graffiti removal case|the graffiti removal is case {v}|the case of the graffiti removal|the reference for the scrub-down of the walls
curtain hemming order|the curtain hemming is order {v}|the order for the curtain hemming|the reference for having the drapes shortened
wasp nest ticket|the wasp nest is ticket {v}|the ticket for the wasp nest|the reference for the stinging insects under the gutter
ski chalet booking|the ski chalet booking is {v}|the booking at the ski chalet|the reference for our cabins at the slopes
billing dispute case|the billing dispute is case {v}|the case of the billing dispute|the reference for the customer's quarrel about wrong charges
hammock stand request|the hammock stand request is {v}|the request for the hammock stand|the reference for getting somewhere to doze between trees
flood rescue report|the flood rescue report is {v}|the report on the flood rescue|the reference of the high-water operation write-up
clock winding invoice|the clock winding invoice is {v}|the invoice for the clock winding|the reference of the bill for adjusting the tower dial
hedge trimming contract|the hedge trimming contract is {v}|the contract for the hedge trimming|the reference of the agreement for getting the bushes cut
trumpet lending agreement|the trumpet lending agreement is {v}|the agreement for the trumpet lending|the reference for hiring the musicians' brass
""",
    "date": """
safari convoy departure|the safari convoy departs at {v}|the departure time of the safari convoy|when the wildlife drive sets off
lantern parade opening|the lantern parade opens at {v}|the opening time of the lantern parade|when the glowing paper-light procession begins
icebreaker launch|the icebreaker launches at {v}|the launch time of the icebreaker|when the polar ship sails
debate semifinal|the debate semifinal is at {v}|the time of the debate semifinal|when the speakers get whittled down
chimney survey|the chimney survey is at {v}|the time of the chimney survey|when the mason climbs up to look at the stack
poker tournament start|the poker tournament starts at {v}|the start time of the poker tournament|when betting for the card prize gets going
toboggan track opening|the toboggan track opens at {v}|the opening time of the toboggan track|when sleds begin sliding for the winter
transformer replacement|the transformer gets replaced at {v}|the time of the transformer replacement|when the voltage unit is swapped out
fencing final|the fencing final is at {v}|the time of the fencing final|when the last two sword fighters face off
barbershop grand opening|the barbershop opens at {v}|the opening time of the barbershop|when the hair salon first welcomes customers
puppet matinee|the puppet matinee is at {v}|the time of the puppet matinee|when the marionette troupe performs
kennel relocation|the kennel relocates at {v}|the time of the kennel relocation|when the dogs get shifted to their other shelter
pottery class start|the pottery class starts at {v}|the start time of the pottery class|when the clay-shaping sessions get going
""",
    "channel": """
beach lifeguards channel|the beach lifeguards chat in {v}|the channel of the beach lifeguards|the room where people with rescue floats talk
pastry team channel|the pastry team chats in {v}|the channel of the pastry team|the room where the cake folks talk
car shares channel|car shares are posted in {v}|the channel for car shares|the room for splitting fuel and seats
climbing crew channel|the climbing crew chats in {v}|the channel of the climbing crew|the room where the boulderers talk
vacation roster channel|the vacation roster is posted in {v}|the channel for the vacation roster|the room that says whose turn it is to rest
microscope requests channel|microscope requests are handled in {v}|the channel for microscope requests|the room for reserving time on the lab's magnifying tube
airport queue channel|airport queue delays are announced in {v}|the channel for airport queue delays|the room for hearing that the passengers' line is long
retired sailors channel|the retired sailors chat in {v}|the channel of the retired sailors|the room for people who left seafaring jobs
vinyl trading channel|vinyls get traded in {v}|the channel for trading vinyls|the room for exchanging music discs
science fiction channel|the science fiction crowd chats in {v}|the channel of the science fiction crowd|the room for spaceship novels
warranty office channel|the warranty office answers in {v}|the channel of the warranty office|the room for getting a gadget into repair again
parade marshals channel|the parade marshals chat in {v}|the channel of the parade marshals|the room for those keeping folks safe at the procession
butterfly tracking channel|butterfly finds are posted in {v}|the channel for butterfly finds|the room for netting moths and monarchs
""",
    "window": """
rink resurfacing window|the rink is resurfaced during {v}|the window for the rink resurfacing|the hours skaters must stay out for smoothing
trombone warmup window|trombone warmup is during {v}|the window for trombone warmup|the hours the band's horns may be blown
barge docking window|barges dock during {v}|the window for docking barges|the hours riverboats may tie up alongside
dam draining window|the dam drains open during {v}|the window for draining the dam|the hours the reservoir's flaps let water out
toddler napping window|toddler napping is during {v}|the window for toddler napping|the hours infants sleep in peace
turbine greasing window|the turbine is greased during {v}|the window for the turbine greasing|the hours the rotor gets checked
circus tent setup window|circus tents are set up during {v}|the window for setting up circus tents|the hours clowns may raise their canvas
cheese smoking window|cheese is smoked during {v}|the window for smoking cheese|the hours the gouda is in the hut
loom rethreading window|the loom is rethreaded during {v}|the window for rethreading the loom|the hours the weaver's big frame gets restrung
canal dredging window|the canal is dredged during {v}|the window for dredging the canal|the hours boats must be off the water for the diggers
passport collection window|passport collection runs during {v}|the window for passport collection|the hours the consulate lets people fetch their papers
forge stoking window|the forge is stoked during {v}|the window for stoking the forge|the hours the smithy is heated hard
brewery tasting window|brewery tastings run during {v}|the window for brewery tastings|the hours guests are handed glasses of fresh beer
""",
}
