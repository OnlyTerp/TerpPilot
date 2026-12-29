"""Thirty explanations that people ask for, each as a good answer to the prompt in draw.py: what a model writes, line for line.

ASKED: {name: (what he asks, the title, [beats])}. They are drawn by easel_test.py and explain_page.py.
"""


def T(id, look=None, text=None, **more):
    return dict(k="thing", id=id, **({"look": look} if look else {}), **({"text": text} if text else {}), **more)


def A(a, b, text=None, **more):
    return {"k": "arrow", "from": a, "to": b, **({"text": text} if text else {}), **more}


def P(part, text, sub=None, **more):
    return dict(k="part", part=part, text=text, **({"sub": sub} if sub else {}), **more)


def N(text):
    return dict(k="note", text=text)


def B(draw, say, **head):
    return dict(head, draw=draw, say=say)


ASKED = dict(
    heatpump=("how does a heat pump work", "How a heat pump works", [
        B([T("out", "heat pump", "Outdoor unit", sub="gathers heat from cold air", at="left")], "A heat pump does not make heat, it moves heat that is already there.", form="scene"),
        B([T("air", "wind", "Cold air, 2 °C", at="top left", tone="blue"), A("air", "out", "a little heat", tone="blue")], "Even winter air holds some heat, and the unit outside picks it up."),
        B([T("squeeze", "compressor", "Compressor", sub="squeezes it hot", at="middle"), A("out", "squeeze", "warm gas")], "A compressor squeezes the gas, and squeezed gas gets hot, like a bicycle pump."),
        B([T("in", "radiator", "Your living room", sub="21 °C", at="right", tone="red"), A("squeeze", "in", "hot, 55 °C", tone="red")], "That hot gas warms the radiators in your living room."),
        B([A("in", "out", "cooled down, goes round again", tone="blue"), N("1 unit of power in, about 3 units of heat out")], "Then it cools, runs back outside and starts again. For one unit of power you get about three of heat.")]),
    sky=("why is the sky blue", "Why the sky is blue", [
        B([T("sun", "sun", "Sunlight", sub="all colours mixed", at="top left", tone="amber")], "Sunlight looks white, but it is all colours mixed together.", form="scene"),
        B([T("air", "air molecules", "Air", sub="tiny molecules", at="middle", size="l"), A("sun", "air", "white light", tone="white")], "On the way to you it runs into the tiny molecules of the air."),
        B([A("air", "eye", "blue bounces everywhere", tone="blue"), T("eye", "eye", "You", at="bottom right")], "Blue light bounces off them in all directions, so blue reaches your eye from everywhere."),
        B([T("red", "sunset", "Red light", sub="goes straight on", at="right", tone="red"), A("air", "red", tone="red")], "Red light mostly goes straight through without bouncing."),
        B([N("At sunset the way through the air is longer: the blue is gone, red is left")], "At sunset the path is longer, so the blue is lost on the way and the red is left.")]),
    livingroom=("plan my living room, it is 5 by 4 metres", "Your living room, 5 by 4 metres", [
        B([dict(k="window", look="window", wall="top", w=2), dict(k="door", look="door", wall="bottom", at="right")], "Here is your room from above, with the window at the top and the door at the bottom right.", form="plan", room=[5, 4]),
        B([T("sofa", "sofa", "Sofa", at="left"), T("tv", "tv", "TV", at="right")], "The sofa goes along the left wall and the TV across from it, so the window does not shine on the screen."),
        B([T("rug", "rug", at="middle"), T("table", "coffee table", "Table", at="middle")], "A rug and a low table hold the middle together."),
        B([T("chair", "armchair", "Reading chair", at="top right"), T("lamp", "lamp", at="top left"), T("shelf", "shelf", "Books", at="bottom left")], "The reading chair gets the daylight by the window, and the books stand by the wall."),
        B([A("tv", "sofa", "3.6 m", tone="lime"), N("The way in from the door stays free")], "That leaves a good distance to the screen and a clear way in from the door.")]),
    dns=("what is a DNS lookup", "What happens when you type an address", [
        B([T("pc", "laptop", "Your PC"), T("dns", "book open", "DNS", sub="the phone book"), T("web", "server", "Website")], "Computers find each other by number, not by name. DNS is the phone book.", form="talk"),
        B([A("pc", "dns", "Where is example.com?")], "You type a name, and your PC first asks DNS where that is."),
        B([A("dns", "pc", "93.184.216.34", dash=True)], "DNS answers with a number, the address of that site."),
        B([A("pc", "web", "Hello, the page please")], "Now your PC knows where to go, and asks the website itself."),
        B([A("web", "pc", "Here it is", dash=True), N("Your PC remembers the number, so next time is faster")], "The page comes back. Your PC keeps the number for a while, so the next visit is quicker.")]),
    photosynthesis=("explain photosynthesis", "How a plant makes its food", [
        B([T("plant", "plant", "Leaf", sub="the kitchen", at="middle", size="l")], "A plant cooks its own food, and the leaf is the kitchen.", form="scene"),
        B([T("sun", "sun", "Sunlight", at="top left", tone="amber"), A("sun", "plant", "energy", tone="amber")], "The power comes from sunlight."),
        B([T("co2", "co2", "Carbon dioxide", at="left"), A("co2", "plant", "from the air", tone="white"), T("water", "droplets", "Water", at="bottom left", tone="blue"), A("water", "plant", "from the roots", tone="blue")], "Carbon dioxide comes in from the air, and water comes up from the roots."),
        B([T("sugar", "glucose", "Sugar", sub="food and wood", at="top right", tone="amber"), A("plant", "sugar", "kept")], "Out of these the leaf builds sugar, which it lives and grows on."),
        B([T("o2", "oxygen", "Oxygen", sub="what we breathe", at="bottom right"), A("plant", "o2", "let go")], "What is left over is oxygen, and that is what we breathe.")]),
    offside=("explain the offside rule", "Offside: when the ball is played", [
        B([dict(k="player", id="gk", team="b", at=[96, 50], text="Keeper"), dict(k="player", id="d1", team="b", at=[66, 30], text="Last defender")], "Offside is about where you stand at the moment the ball is played to you.", form="pitch"),
        B([dict(k="line", x=66, text="Offside line")], "Draw a line level with the last defender in front of the keeper."),
        B([dict(k="player", id="p", team="a", at=[22, 62], text="Passer"), dict(k="ball", look="ball", at=[27, 58])], "Here is the player with the ball."),
        B([dict(k="player", id="s", team="a", at=[82, 66], text="Offside", tone="amber"), A("p", "s", "pass", tone="amber")], "This striker is past the line when the pass is played, so that is offside."),
        B([dict(k="player", id="s2", team="a", at=[58, 84], text="Onside"), N("Level with the defender still counts as onside")], "This one starts behind the line and may run through. Level is still fine.")]),
    mortgage=("how does a mortgage pay down", "Why a mortgage starts so slowly", [
        B([dict(k="bars", names=["Interest", "Pays off the loan"], data=[["Year 1", 11933, 2456], ["Year 10", 10180, 4209], ["Year 20", 6732, 7658], ["Year 30", 457, 13932]])], "You pay the same amount every year, but what it buys changes a lot.", form="chart", y="Paid in that year, $200,000 at 6%", unit="$"),
        B([], "In the first year most of it is interest, and hardly any of the loan goes away."),
        B([], "As the loan shrinks, so does the interest, and more of each payment pays it off."),
        B([N("Extra payments help most in the first years")], "That is why an extra payment early on saves you the most.")]),
    watercycle=("explain the water cycle", "The water cycle", [
        B([T("sea", "sea", "Sea", tone="blue")], "The same water goes round and round, and the sun drives it.", form="cycle", of=4),
        B([T("vapour", "droplets", "Vapour", sub="rises, invisible"), A("sea", "vapour", "sun warms it")], "The sun warms the sea, and water rises as vapour that you cannot see."),
        B([T("cloud", "cloud", "Cloud"), A("vapour", "cloud", "cools")], "High up it cools, and turns into the drops that make a cloud."),
        B([T("rain", "rain cloud", "Rain and snow"), A("cloud", "rain", "drops grow heavy")], "When the drops get heavy, they fall as rain or snow."),
        B([A("rain", "sea", "rivers"), dict(T("sun", "sun", "Sun", tone="amber"), at="middle")], "Rivers carry it back to the sea, and it all begins again.")]),
    rocket=("how does a rocket work", "How a rocket pushes itself up", [
        B([T("rocket", "rocket")], "A rocket is mostly a tank with an engine that throws gas down.", form="parts"),
        B([P("fuel", "Fuel"), P("oxygen", "Liquid oxygen", "there is no air in space")], "It carries fuel, and also its own oxygen, because there is no air up there."),
        B([P("engine", "Engine", "burns both together")], "The engine mixes the two and burns them at more than three thousand degrees."),
        B([P("exhaust", "Hot gas", "shoots down")], "The hot gas shoots out at the bottom with enormous speed."),
        B([P("payload", "Satellite", "a few percent of the weight"), N("Gas goes down, so the rocket goes up")], "And because the gas is pushed down, the rocket is pushed up. Only a few percent is payload.")]),
    cell=("what are the parts of a cell", "Inside an animal cell", [
        B([T("cell", "cell")], "A cell is like a small town with a wall around it.", form="parts"),
        B([P("nucleus", "Nucleus", "keeps the DNA"), P("membrane", "Membrane", "decides what gets in")], "The nucleus is the town hall with the plans, and the membrane is the gate."),
        B([P("mitochondria", "Mitochondria", "the power stations")], "Mitochondria turn sugar into energy."),
        B([P("ribosomes", "Ribosomes", "build proteins"), P("golgi", "Golgi", "packs and sends")], "Ribosomes are the workshops, and the Golgi is the post office."),
        B([P("cytoplasm", "Cytoplasm", "the jelly in between")], "All of it floats in a jelly called cytoplasm.")]),
    heart=("how does the heart pump blood", "One heart, two pumps", [
        B([T("heart", "heart")], "Your heart is two pumps side by side that beat together.", form="parts"),
        B([P("vena cava", "From the body", "used blood", side="left"), P("right atrium", "Right atrium", side="left")], "Used blood comes back from the body into the right side."),
        B([P("right ventricle", "Right ventricle", "pumps to the lungs", side="left")], "The right ventricle pushes it to the lungs, where it picks up oxygen."),
        B([P("left atrium", "Left atrium", "fresh from the lungs", side="right"), P("left ventricle", "Left ventricle", "the strongest muscle", side="right")], "Fresh blood returns on the left, and the strongest muscle takes over."),
        B([P("aorta", "Aorta", "out to the whole body", side="right"), N("Blue is used blood, red is fresh")], "It drives the blood through the aorta to the whole body.")]),
    spacerace=("make me a timeline of the space race", "The space race in twelve years", [
        B([dict(T("a", "satellite", "Sputnik", sub="first satellite"), date="1957")], "It began in 1957 with a beeping ball called Sputnik.", form="timeline", of=5),
        B([dict(T("b", "user", "Gagarin", sub="first person in space"), date="1961")], "Four years later Yuri Gagarin flew once around the Earth."),
        B([dict(T("c", "footprints", "Leonov", sub="first spacewalk"), date="1965")], "In 1965 Alexei Leonov stepped out of his ship."),
        B([dict(T("d", "moon", "Apollo 8", sub="around the Moon"), date="1968")], "At the end of 1968 three Americans circled the Moon."),
        B([dict(T("e", "flag", "Apollo 11", sub="on the Moon"), date="1969")], "And in July 1969 Armstrong and Aldrin walked on it.")]),
    circuit=("why does a lamp light up, explain a simple circuit", "A lamp needs a full circle", [
        B([T("b", "battery", "Battery", sub="pushes")], "Electricity only flows when it can get all the way round.", form="circuit", of=4),
        B([T("s", "closed switch", "Switch", sub="closed")], "The switch closes the gap in the wire."),
        B([T("l", "lamp", "Lamp", sub="gets hot and glows", tone="amber")], "The current squeezes through the thin wire of the lamp, which glows."),
        B([T("r", "resistor", "Resistor", sub="slows the flow")], "A resistor holds the current back so that nothing burns out."),
        B([dict(k="arrow", text="Current flows round and round")], "Open the switch anywhere, and it stops everywhere at once.")]),
    fork=("show me what a fork is in chess", "The fork: one knight, two targets", [
        B([dict(k="text", id="1", text="The knight jumps to c7")], "A fork attacks two pieces at once, and only one can run away.", form="chess", fen="r1b1k2r/pp1pqppp/2n2n2/1N2p3/8/8/PPP1QPPP/R1B1KB1R"),
        B([A("b5", "c7")], "The white knight goes from b5 to c7."),
        B([dict(k="mark", on="e8", text="It checks the king, so the king has to move", tone="red"), A("c7", "e8", tone="red")], "There it gives check, so Black has to move the king."),
        B([dict(k="mark", on="a8", text="And then it takes the rook", tone="red"), A("c7", "a8", tone="red")], "And next the knight takes the rook in the corner for free.")]),
    neural=("how does a neural network learn", "How a neural network learns", [
        B([T("in", None, "Input", sub="pixels of a photo", count=5)], "A neural network is layers of simple dots that pass numbers on.", form="net", of=4),
        B([T("h1", None, "Finds edges", count=6), T("h2", None, "Finds shapes", count=6)], "The first layers pick out edges, the next ones put them together into shapes."),
        B([T("out", None, "Output", sub="cat 92%, dog 8%", count=2, tone="lime")], "The last layer says what it sees, for instance a cat."),
        B([A("out", "in", "wrong? nudge every line a little", tone="red"), N("Millions of small nudges: that is the learning")], "If that is wrong, every connection is nudged a little, millions of times.")]),
    homewifi=("how does my home network fit together", "Your home network", [
        B([T("r", "router", "Router", sub="hands out addresses", at="middle")], "Everything at home talks through one box, the router.", form="hub", of=5),
        B([T("net", "globe", "Internet"), A("net", "r", "one line in")], "One line brings the internet in."),
        B([T("pc", "laptop", "Laptop"), T("phone", "smartphone", "Phone")], "Laptop and phone reach it through the air."),
        B([T("tv", "tv", "TV"), T("printer", "printer", "Printer")], "TV and printer hang on it as well, by cable or by Wi-Fi."),
        B([N("Slow on every device? Look at the line in, not at the devices")], "So if everything is slow at once, it is the line and not your laptop.")]),
    interest=("show me how compound interest works", "Compound interest: slow, then fast", [
        B([dict(k="curve", id="c", text="Left to grow at 7%", points=[[0, 10000], [5, 14026], [10, 19672], [15, 27590], [20, 38697], [25, 54274], [30, 76123]])], "Put ten thousand away at seven percent and do not touch it.", form="chart", x="Years", y="What you have", unit="$"),
        B([dict(k="curve", id="s", text="Interest taken out", points=[[0, 10000], [30, 31000]])], "If you take the interest out each year, it grows in a straight line."),
        B([dict(k="mark", at=[10, 19672], text="Doubled after 10 years")], "Left alone, it doubles in about ten years."),
        B([dict(k="mark", at=[30, 76123], text="$76,000", tone="lime"), N("The last ten years bring more than the first twenty")], "After thirty years it is seventy six thousand, and most of that came at the end.")]),
    seasons=("why do we have seasons", "Seasons come from the tilt", [
        B([dict(T("sun", "sun", "Sun", tone="amber"), at="middle")], "It is not the distance to the sun, it is the tilt of the Earth.", form="cycle", of=4),
        B([T("mar", "tilted earth", "March", sub="spring in the north")], "The axis always points the same way while we travel round."),
        B([T("jun", "tilted earth", "June", sub="north leans to the sun")], "In June the north leans towards the sun: long days, summer."),
        B([T("sep", "tilted earth", "September", sub="autumn")], "In September both halves get the same light."),
        B([T("dec", "tilted earth", "December", sub="north leans away"), N("In the south it is the other way round")], "In December the north leans away, and it is winter there.")]),
    moon=("why does the moon change its shape", "The phases of the moon", [
        B([T("a", "new moon", "New moon", sub="day 0")], "The moon is always half lit. We just see more or less of that half.", form="row", of=5),
        B([T("b", "waxing crescent", "Crescent", sub="day 4")], "After a few days a thin crescent shows."),
        B([T("c", "first quarter", "First quarter", sub="day 7")], "After a week we see it from the side, and half of it is bright."),
        B([T("d", "waxing gibbous", "Gibbous", sub="day 11")], "Then it fills up more and more."),
        B([T("e", "full moon", "Full moon", sub="day 15"), N("Then the same way back, 29 and a half days in all")], "After two weeks we look straight at the lit side: full moon.")]),
    vaccine=("how does a vaccine work", "How a vaccine trains your body", [
        B([T("shot", "syringe", "Vaccine", sub="a harmless piece of the virus")], "A vaccine is a fire drill for your body.", form="row", of=4),
        B([T("cell", "white blood cell", "Defence cells", sub="learn what it looks like")], "Your defence cells meet a harmless piece and learn its shape."),
        B([T("anti", "antibodies", "Antibodies", sub="made to fit")], "They build antibodies that fit it like a key."),
        B([T("virus", "virus", "Real virus", sub="caught at once"), N("It takes about two weeks to build up")], "When the real virus comes, it is caught before it can spread.")]),
    market=("explain supply and demand", "Supply and demand", [
        B([dict(k="curve", id="d", text="Demand", tone="blue", points=[[1, 9], [3, 6.2], [5, 4.4], [9, 2]])], "When something gets cheaper, people want more of it.", form="chart", x="How much is sold", y="Price", numbers=False),
        B([dict(k="curve", id="s", text="Supply", tone="amber", points=[[1, 1.6], [3, 2.9], [5, 4.4], [9, 8.6]])], "When it gets dearer, sellers offer more."),
        B([dict(k="mark", at=[5, 4.4], text="The price settles here", tone="lime")], "Where the two lines cross, the price settles."),
        B([N("Too dear: things stay on the shelf. Too cheap: they sell out.")], "Above that things stay on the shelf, and below it they sell out.")]),
    earth=("what is inside the earth", "What is under your feet", [
        B([T("crust", None, "Crust", sub="5 to 70 km, we live on it", h=.12)], "If the Earth were an apple, we would live on its skin.", form="layers", round=True, of=4),
        B([T("mantle", None, "Mantle", sub="hot rock, 2,900 km", tone="amber", h=1.6)], "Under it is the mantle, hot rock that creeps slowly."),
        B([T("outer", None, "Outer core", sub="liquid iron", tone="red")], "Then comes liquid iron, and its motion makes the magnetic field."),
        B([T("inner", None, "Inner core", sub="solid iron, over 5,000 °C", tone="red"), N("The deepest hole ever drilled is 12 km")], "The middle is solid iron, about as hot as the surface of the sun.")]),
    italy=("plan a train trip through Italy, Rome, Florence, Venice, Milan", "Italy by train in eight days", [
        B([dict(k="place", id="rome", at=[41.9, 12.5], text="Rome", sub="3 nights")], "Start in Rome and give it three nights.", form="map"),
        B([dict(k="place", id="flo", at=[43.77, 11.25], text="Florence", sub="2 nights"), A("rome", "flo", "1 h 30")], "An hour and a half north is Florence."),
        B([dict(k="place", id="ven", at=[45.44, 12.33], text="Venice", sub="2 nights"), A("flo", "ven", "2 h 15")], "Then over the mountains to Venice."),
        B([dict(k="place", id="mil", at=[45.46, 9.19], text="Milan", sub="fly home"), A("ven", "mil", "2 h 25")], "And across to Milan for the last evening and the flight home.")]),
    cars=("compare an electric car with a petrol car", "Electric or petrol", [
        B([T("e", "plug-zap", "Electric"), T("p", "fuel", "Petrol")], "Both take you there. The difference is where the money and the time go.", form="compare"),
        B([dict(k="row", text="100 km cost", values=["about $4", "about $11"], best=1)], "Driving on power is much cheaper."),
        B([dict(k="row", text="Filling up", values=["30 min", "5 min"], best=2)], "Filling up is quicker with petrol."),
        B([dict(k="row", text="Service", values=["little", "oil, belts, exhaust"], best=1)], "The electric one has far fewer parts that wear out."),
        B([dict(k="row", text="Long trips", values=["plan a stop", "just go"], best=2), N("Can you charge at home? Then electric is the easy choice")], "On long trips petrol is still simpler. If you can charge at home, electric wins.")]),
    foodweb=("explain a food chain", "Who eats whom", [
        B([T("sun", "sun", "Sun", sub="all energy starts here", tone="amber")], "Every meal goes back to the sun.", form="row", of=5),
        B([T("grass", "wheat", "Grass")], "Grass catches the light and stores it."),
        B([T("mouse", "rat", "Mouse")], "The mouse eats the grass and gets about a tenth of that energy."),
        B([T("cat", "cat", "Cat")], "The cat eats the mouse, and again only a tenth arrives."),
        B([T("eagle", "bird", "Eagle"), N("At each step about 90% is lost as heat")], "That is why there are so few eagles and so much grass.")]),
    company=("draw how our company is set up: Ana runs it, Ben does product with Cleo and Dan, Eva does sales with Finn", "Who works with whom", [
        B([T("ana", "user", "Ana", sub="runs it")], "At the top is Ana, who runs the company.", form="tree"),
        B([T("ben", "user", "Ben", sub="product", under="ana"), T("eva", "user", "Eva", sub="sales", under="ana")], "Ben leads product, and Eva leads sales."),
        B([T("cleo", "user", "Cleo", under="ben"), T("dan", "user", "Dan", under="ben")], "Cleo and Dan build with Ben."),
        B([T("finn", "user", "Finn", under="eva")], "And Finn sells together with Eva.")]),
    engine=("how does a car engine work", "Four strokes, one push", [
        B([T("1", "intake", "1 Suck", sub="air and fuel in")], "Each cylinder does the same four things, over and over.", form="row", of=4),
        B([T("2", "compression", "2 Squeeze", sub="piston goes up")], "The piston comes up and squeezes the mix."),
        B([T("3", "power", "3 Bang", sub="this one drives the car", tone="lime")], "A spark sets it off, and the blast pushes the piston down."),
        B([T("4", "exhaust", "4 Blow", sub="burnt gas out"), N("At 3,000 turns a minute that is 25 bangs a second in each cylinder")], "The piston comes up again and pushes the burnt gas out.")]),
    noise=("how do noise cancelling headphones work", "How noise is cancelled", [
        B([dict(k="wave", id="n", text="Noise", fn="sin(x)", sub="what the plane does", tone="red")], "Sound is a wave that pushes and pulls the air.", form="waves"),
        B([dict(k="wave", id="a", text="Headphones", sub="the same wave, upside down", fn="-sin(x)", op="+")], "The headphones listen and play the same wave upside down."),
        B([dict(k="wave", id="q", text="Your ear", sub="quiet", fn="0.06*sin(x)", tone="lime", op="=")], "One pushes while the other pulls, so almost nothing is left."),
        B([N("Works best on a steady hum, less on voices")], "It works best on a steady hum, because voices change too fast.")]),
    tides=("what causes the tides", "Why the sea rises twice a day", [
        B([T("earth", "tides")], "The moon pulls on the Earth, and the sea can give way.", form="parts"),
        B([P("moon", "Moon", "pulls the water")], "The moon is far away, but its pull reaches us."),
        B([P("near side", "High tide", "pulled up")], "On the side that faces it, the water is pulled up."),
        B([P("far side", "High tide", "left behind")], "On the far side the water stays behind, and that makes a second bulge."),
        B([P("low tide", "Low tide", "water has gone to the sides"), N("The Earth turns through both bulges every day")], "In between it is low. We turn through all of it once a day, so high tide comes twice.")]),
    budget=("where does my money go: rent 1200, food 500, car 350, fun 250, savings 200", "Where 2,500 a month goes", [
        B([dict(k="slice", id="a", text="Rent", value=1200), dict(k="slice", id="b", text="Food", value=500), dict(k="slice", id="c", text="Car", value=350), dict(k="slice", id="d", text="Fun", value=250), dict(k="slice", id="e", text="Savings", value=200)], "Almost half of your money is gone before the month begins.", form="pie"),
        B([], "Rent takes forty eight percent, and that is the part you cannot change quickly."),
        B([], "Food and the car together are about a third."),
        B([N("Half the car money would double what you save")], "If the car cost half, you would nearly double your savings.")]),
)
