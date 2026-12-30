"""The finished blocks for Roblox games: every block with several settings, every pair that makes sense, and what a model's answer becomes.
What plays needs the Luau tools (TERPPILOT_LUAU); the rest is plain Python. `python lab/studioblocks_test.py Pairs` runs one part."""
from here import ROOT
import json
import re
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

sys.path.insert(0, ROOT)
import pc
import studioblocks as b
import studiowish as w


def B(block, name, at="", **set_):
    return dict(block=block, name=name, at=at, set=set_)


def one(block, name, **set_):
    return dict(blocks=[B(block, name, **set_)])


def plan(blocks, links=(), say="x", game=False):
    got, wrong = b.understood(say, json.dumps(dict(name="Lab", blocks=blocks, links=links)), game)
    assert not wrong, wrong
    return got


def luau():
    try:
        return w.tool("luau")
    except pc.Trouble:
        return None


KNOB = B('button','RedKnob',color='red')
CASES = [
one('door','CoinDoor',color='blue',needs='Coins',amount=10,seconds=5),
one('door','ShopDoor',moves='swing',opens='near',slow=2.5,sound='whoosh'),
one('door','CastleGate',style='gate',moves='lift',opens='use',needs='Keys',takes='yes',seconds=0,message='The gate is open'),
one('door','Trap',style='trapdoor',opens='touch',moves='swing',seconds=3),
one('door','Hidden',style='wall',opens='near',moves='slide',color='grey'),
dict(blocks=[KNOB,B('door','FogWall',style='fog',moves='fade',starts='open',color='white',seconds=0)],links=[['RedKnob','FogWall']]),
one('button','GreenPad',style='pad',color='green',text='Step',sound='click',gives='Coins',worth=3),
one('button','IronRock',style='rock',text='Mine',gives='Iron',wait=3,burst='dust'),
one('button','Smelter',style='furnace',text='Smelt',needs='Iron',all='yes',gives='Bars',worth=2,sound='boom',shake='yes'),
one('button','Stall',style='counter',text='Sell',needs='Bread',amount=2,takes='yes',gives='Coins',worth=5,message='Sold!'),
one('button','OldBell',style='bell',text='Ring',sound='chime',motion='sway',label='Ring me',glow='yes'),
one('button','Lever',style='lever'),one('button','Field',style='plot',text='Harvest',gives='Wheat'),one('button','OakTree',style='tree',text='Chop',gives='Wood',hold=1),one('button','BigOven',style='oven',size=1.5),one('button','Workbench',style='bench'),one('button','Wishing',style='well'),one('button','Soda',style='machine',aura='steam'),
one('zone','Secret',style='hidden',message='You found it!',gives='Coins',worth=50,once='yes'),
one('zone','Healing',style='ring',every=2,color='pink',sound='beep'),
one('zone','Goal',style='finish',burst='confetti',gives='Wins'),
one('zone','Meeting',style='pad',players=3,shake='yes'),one('zone','Archway',style='arch'),
one('timer','RoundClock',text='Round',seconds=14,warn=5,warncolor='yellow',beeps='yes'),
one('timer','Loop',seconds=6,again='yes',pause=3,warn=0),
dict(blocks=[KNOB,B('timer','Rush',seconds=8,warn=3)],links=[['RedKnob','Rush']]),
one('pickup','Coin',motion='spin',sound='chime',count=6),one('pickup','Gem',style='gem',color='purple',motion='bob',glow='yes',spread='circle',back=0,gives='Gems'),one('pickup','GoldKey',style='key',count=1,gives='Keys',burst='sparkles'),one('pickup','Magnet',magnet=10,count=3,spread='scatter',motion='pulse'),
one('pickup','HealOrb',style='orb',color='red',count=2),one('pickup','Elixir',style='potion',count=1),one('pickup','Apple',style='fruit',color='red',gives='Apples'),one('pickup','Parcel',style='box'),one('pickup','StarBit',style='star',aura='sparkles',back=2),
dict(blocks=[B('tool','Sword',damage=200),B('enemy','Zombie',back=1),B('quest','Kills',target=3,again='yes',text='Kills'),B('pickup','PowerUp',style='star',count=1,gives='Power')],links=[['Zombie','Kills'],['Kills','PowerUp']]),one('chest','LootChest',slow=2,gives='Coins',worth=25,sound='fanfare',glow='yes'),one('chest','Crate',style='crate',opens='near',needs='Keys',takes='yes'),one('chest','Gift',style='present',again=20,gives='Gems',color='red'),
one('mover','Lift',style='elevator',way='up',studs=30,seconds=4,wait=3,stops=3,sound='chime'),one('mover','SidePad'),one('mover','Raft',style='raft',way='away',seconds=5,studs=20),dict(blocks=[KNOB,B('mover','Cart',style='cart',way='away')],links=[['RedKnob','Cart']]),
one('platforms','Steps'),one('platforms','Crumble',kind='falls',delay=2,color='brown'),one('platforms','Blink',kind='blinks',back=2,color='cyan'),one('platforms','IcePath',kind='slippery',climb=1),dict(blocks=[KNOB,B('platforms','Bridge',kind='falls',space=0,count=4,shake='yes')],links=[['RedKnob','Bridge']]),one('platforms','Quick',kind='falls',delay=0,warns='no'),
one('bouncer','Tramp',sound='boing',burst='dust'),one('bouncer','Launch',style='pad',studs=60,ahead=40,color='cyan'),one('bouncer','Shroom',style='mushroom',studs=18),one('bouncer','Coil',style='spring',squish='no'),
one('hazard','Lava',moves='spreads',speed=2,aura='smoke'),one('hazard','Spikes',style='spikes',damage=30,off=3,on=3,warns=1),one('hazard','Laser',style='laser',moves='slides',damage=20,width=10),one('hazard','Saw',style='saw',width=6,moves='spins',damage=40,sound='slash'),one('hazard','KillBar',style='bar',width=14,moves='spins'),one('hazard','AcidPool',style='acid',color='green',moves='rises',damage=10),dict(blocks=[KNOB,B('hazard','Inferno',style='fire',damage=25)],links=[['RedKnob','Inferno']]),
one('teleporter','Warp',color='blue',sound='whoosh'),one('teleporter','Gateway',style='portal',twoway='yes',needs='Gems',amount=3),dict(blocks=[B('teleporter','Hop',to='Island'),B('prop','Island',what='tower')]),
one('checkpoint','Flagpost',sound='fanfare',message='Checkpoint!',glow='yes'),one('checkpoint','Stage',style='pad',count=3),one('checkpoint','Archpoint',style='arch',lit='gold'),
one('spawner','Boulders',every=2,hurts=20,width=8),one('spawner','Meteors',what='meteor',every=4,glow='yes',color='orange'),one('spawner','FruitRain',what='fruit',gives='Fruit',every=1),dict(blocks=[KNOB,B('spawner','BallDrop',what='ball')],links=[['RedKnob','BallDrop']]),
one('tool','Blade',wait=2,trail='yes',sound='slash'),one('tool','Juice',style='potion',uses=2,damage=0,burst='sparkles'),dict(blocks=[KNOB,B('tool','Torch',style='torch',damage=0,color='orange')],links=[['RedKnob','Torch']]),one('tool','Axe',style='axe'),one('tool','Hammer',style='hammer',wait=3),one('tool','Wand',style='wand',color='purple',burst='confetti'),one('tool','Rod',style='rod',damage=0),one('tool','Pie',style='food',damage=0,uses=1),
one('boost','SpeedPad',style='pad',to=40,seconds=4,shows='yes',burst='sparkles'),one('pickup','Hopper',bounces='yes',motion='spin',count=2),one('display','CyanCount',shows='number',color='cyan'),one('prop','Slide',what='ramp'),one('platforms','Whirl',turns='yes',count=3),one('npc','Trader',talks='use',waves='yes',says=['Bring me gems']),one('platforms','Planks',made='wood',space=0,sound='click'),one('machine','FastDrill',better='speed'),one('pickup','Tagged',label='Mushroom',count=3),one('display','Pulse',shows='health',style='bar',warns=60,below=25),one('display','Warny',shows='health',style='words',warns=50),one('ability','Floaty',what='doublejump',power=40,floats=2),one('enemy','Big',style='robot',size=3,health=1000,moves='still',damage=25,rage='yes'),one('boost','Haste',style='hidden',to=30,inside='yes'),one('boost','Lake',style='water',to=8,inside='yes',color='blue'),one('boost','MoonZone',style='ring',what='gravity',to=30,inside='yes'),one('boost','MedPad',style='pad',what='heal',to=50),dict(blocks=[B('pickup','JumpPotion',style='potion',count=1,gives='Potions'),B('boost','HighJump',what='jump',to=20,seconds=6,shows='yes')],links=[['JumpPotion','HighJump']]),one('boost','Giant',style='pad',what='size',to=200,seconds=5),one('boost','Swamp',style='mud',to=6,inside='yes'),
one('npc','Smith',says=['Hello {name}!','Need a sword?'],waves='yes',talks='near',shirt='red'),one('npc','Guide',says=['Jump over the lava.'],mark='yes',gives='Coins',worth=10,once='yes'),one('npc','Farmer',says=['Bring me 3 apples.'],needs='Apples',amount=3,takes='yes',thanks='Thank you {name}, here are coins',gives='Coins',worth=30),one('npc','Wanderer',says=['Nice day'],wanders='yes',size=1.4),
dict(blocks=[B('tool','Sword'),B('enemy','Zombie',count=2,drops='Coins',worth=5,back=6)]),one('enemy','Boss',style='robot',size=2.5,health=500,wait=2,warns=1,sound='roar',shake='yes',sees=26),one('enemy','Slimey',style='slime',moves='patrol',damage=5),one('enemy','Spook',style='ghost',fades='yes'),dict(blocks=[KNOB,B('enemy','Spider',style='spider',color='purple')],links=[['RedKnob','Spider']]),dict(blocks=[B('tool','Sword',damage=60),B('enemy','King',health=300,rage='yes',style='guard')]),
one('pet','Kitty',called='Momo',gap=6),one('pet','Drake',style='dragon',color='green',glow='yes',lag=1),dict(blocks=[KNOB,B('pet','Pup',style='dog')],links=[['RedKnob','Pup']]),
one('shop','Store',items=[dict(name='Speed Potion',price=10,does='speed',to=24),dict(name='Apple',price=3,does='item',item='Apples',to=1),dict(name='Trail',price=20,was=40,does='trail'),dict(name='High Jump',price=5,does='jump'),dict(name='Medkit',price=1,does='heal')]),
one('machine','Factory'),one('machine','AutoMine',auto='yes',upgrades=1,what='Ore',gives='Gold'),
one('leaderboard','Ranking',shows='Coins, Wins',top=3),one('leaderboard','BestTimes',shows='Seconds',low='yes',top=2,title='Fastest runs'),
one('quest','GemHunt',text='Gems',counts='Gems',target=3,bar='yes',gives='Coins',worth=100,sound='fanfare'),dict(blocks=[B('pickup','Shell',count=3,gives='Shells'),B('quest','ShellCount',target=3,text='Shells')],links=[['Shell','ShellCount']]),dict(blocks=[B('npc','Elder',says=['Find 2 roses']),B('quest','Roses',counts='Roses',target=2,begins='signal')],links=[['Elder','Roses']]),
one('display','CoinCount',pops='yes',color='gold'),one('display','HealthBar',shows='health',style='bar',below=20,color='green'),one('display','Hearts',shows='health',style='hearts',color='red'),one('display','Tip',shows='text',text='Press E to open',fades=5,place='top'),one('display','Crowd',shows='players',place='topright'),dict(blocks=[KNOB,B('display','Banner',shows='text',text='Look out!',fades=3)],links=[['RedKnob','Banner']]),one('display','Speedo',shows='speed',place='bottom'),one('display','LifeNumber',shows='health'),
one('menu','MainMenu',entries=[dict(text='How to play',does='page',says='Walk into coins'),dict(text='Mute music',does='music'),dict(text='Bag',does='bag')]),dict(blocks=[B('menu','MainMenu',entries=[dict(text='Mute music',does='music'),dict(text='Call pet',does='link')]),B('sounds','Tune',kind='music'),B('sounds','Breeze'),B('pet','Buddy')],links=[['MainMenu','Buddy']]),
one('teams','Sides'),one('teams','Pick',teams='Lions, Wolves, Bears',choose='pads',message='Go team!'),
one('sky','DayNight',minutes=10),one('sky','Night',minutes=0,hour=0,moon=25),one('sky','Haze',minutes=0,fog=150),dict(blocks=[KNOB,B('sky','RedSky',minutes=0,tint='red')],links=[['RedKnob','RedSky']]),
one('weather','Rain',builds=60),one('weather','Blizzard',kind='snow',faster=2,strength=9),dict(blocks=[B('weather','Drizzle',strength=2),B('prop','Hut',what='house')]),dict(blocks=[KNOB,B('weather','LeafFall',kind='leaves')],links=[['RedKnob','LeafFall']]),
one('sounds','Hum',kind='hum',where='place',width=20),one('sounds','HighWind',where='high',width=40),
one('sign','Rules',text='Be kind\nNo running'),one('sign','Pointer',style='arrow',text='Start here',motion='bob'),one('sign','Note',style='note',text='The code is 4821'),one('sign','ShopSign',style='wall',text='Shop',color='red'),
*[one('prop','My'+w.title(),what=w,count=2 if i%3==0 else 1) for i,w in enumerate("bench lamp campfire tree bush flower rock crystal fence bridge ladder house cave tower waterfall pond fountain statue flag windmill scarecrow barrel arch cloud butterfly ring sofa table wall path mushroom pillar".split())],
dict(blocks=[B('button','Workbench',style='bench'),B('prop','Camp',what='campfire')],links=[['Workbench','Camp']]),dict(blocks=[B('tool','Sword',damage=100),B('timer','Wave',seconds=8,again='yes',pause=0),B('enemy','Zombie',count=2)],links=[['Wave','Zombie']]),
one('vehicle','RaceCar',speed=70),one('vehicle','Karts',style='kart',count=2,color='blue'),
one('effect','Volcano',every=5,sound='boom',shake='yes',burst='smoke'),dict(blocks=[KNOB,B('effect','Bang',flash='yes',blast='yes',dark=1)],links=[['RedKnob','Bang']]),
one('ability','AirJump',sound='whoosh',power=45),one('ability','Run',what='sprint',power=28,stamina=4),one('ability','Float',what='glide',power=12),one('ability','Dash',what='dash',key='Q',power=80),one('ability','Sneak',what='crouch',key='C'),one('ability','Dust',what='landing',power=15,burst='dust'),
one('respawn','Back',seconds=4,dark='yes'),one('saving','Keep',keeps='Coins, Wins'),
]

# One of each that notices something, and one of each that can be set off
OUT = [[B('button','Knob')],[B('zone','Spotted')],[B('timer','Clock',seconds=5)],[B('pickup','Coin',count=3)],[B('chest','Loot',gives='Gems')],[B('mover','Lift',way='up')],[B('door','Entry',opens='touch')],[B('platforms','Crumble',kind='falls')],[B('bouncer','Tramp')],[B('hazard','Acid',style='acid',damage=5)],
 [B('teleporter','Warp')],[B('checkpoint','Flagpost')],[B('tool','Blade')],[B('boost','SpeedPad',style='pad')],[B('npc','Smith')],[B('enemy','Zombie'),B('tool','Sword',damage=100)],[B('shop','Store',items=[dict(name='Pass',price=5,does='link')])],[B('machine','Factory')],[B('quest','Hunt',counts='Gems',target=2)],
 [B('menu','Chooser',entries=[dict(text='Go',does='link')])],[B('teams','Sides',choose='pads')],[B('sky','DayNight',minutes=2)],[B('vehicle','Car')],[B('ability','AirJump')],[B('effect','Rumble',every=4)],[B('respawn','Comeback')]]
IN = [B('door','Gate'),B('timer','Rush',seconds=9),B('chest','Prize',gives='Stars'),B('mover','Cart'),B('pickup','Drop',count=2),B('platforms','Bridge',kind='falls',space=0),B('prop','Statue',what='statue'),B('hazard','Laser',style='laser',damage=10),B('teleporter','Hop'),B('spawner','Rocks'),B('tool','Torch',style='torch',damage=0),B('boost','HighJump',what='jump',to=20),B('npc','Guide'),
 B('enemy','Slimey',style='slime'),B('pet','Kitty'),B('quest','Count',target=5),B('display','Banner',shows='text',text='Look out'),B('sky','Dusk',minutes=0,tint='red'),B('weather','Drizzle'),B('sounds','Breeze'),B('vehicle','Kart',style='kart'),B('effect','Bang',flash='yes',sound='boom')]

# A dead player has no body to move, one who sits can't sit again, each bounce starts a clock anew, and there is one sky
APART = {("respawn", x) for x in ("teleporter", "tool", "boost", "vehicle", "enemy", "pet", "hazard")} | {("vehicle", "vehicle"), ("vehicle", "hazard"), ("ability", "vehicle"), ("bouncer", "timer"), ("sky", "sky")}


def played(p, only=None):
    """What went wrong with a plan. only: checks whose description holds this."""
    p, _ = b.laid(p)
    demands = tuple(d for d in b.demands(p) if not only or only in d.want)
    r = w.Rehearsal(w.Wish("x", p.name, demands=demands, limits=()), b.compiled(p), ours=True)
    tree, wrong = r.tree()
    if not demands or not tree:
        return ["nothing to check" if tree else str(wrong)]
    verdicts, faults = r.played(b.kept(replace(p, key="lab"), tree))
    return [*faults, *(f"{list(d.steps)}: {v}" for d, v in zip(demands, verdicts) if v)]


class Words(unittest.TestCase):
    def test_a_whole_game_is_known_from_a_part_of_his(self):
        for text in ("Make me an obby where each checkpoint is a jump pad.", "Build a dodgeball arena where players hit targets and score points.", "Make a treasure hunt where chests fill a backpack.", "Create an item game where players pick up keys around the map."):
            self.assertTrue(b.requested(text), text)
        for text in ("Let's add a checkpoint every time you finish a hard obby section.", "The coins in my tycoon should spin.", "I want a shop where players buy a sword with coins."):
            self.assertFalse(b.requested(text), text)

    """What a model writes becomes a plan that can be played, and never more than it says."""

    def test_the_library_says_what_each_block_takes(self):
        self.assertGreaterEqual(len(b.blocks()), 25)
        for x in b.blocks().values():
            self.assertTrue(x.what and x.parts.get("build") is not None, x.name)
            for s in x.settings.values():
                self.assertTrue(s.doc, (x.name, s.name))
                if s.default not in (None, ""):
                    self.assertEqual(b.read(s, s.default if not isinstance(s.default, tuple) else list(s.default)), s.default, (x.name, s.name))
        self.assertEqual({c["blocks"][-1]["block"] for c in CASES} | {c["blocks"][0]["block"] for c in CASES}, set(b.blocks()))      # none without a proof

    def test_a_value_beside_the_limits_becomes_the_nearest(self):
        door = plan([B("door", "Gate", color="navy blue", seconds=99999, opens="nearby", width="12 studs", nonsense=3)]).uses[0]
        self.assertEqual((door["color"], door["seconds"], door["opens"], door["width"]), ("blue", 600, "near", 12))
        self.assertNotIn("nonsense", door.set)
        self.assertEqual(plan([dict(block="door", name="Gate", set=dict(react=dict(sound="chime")))], say="a door with a chime").uses[0]["sound"], "chime")
        lava = plan([B("lava", "Floor")]).uses[0]
        self.assertEqual((lava.kind, lava["style"], lava.name), ("hazard", "lava", "TheFloor"))      # Floor is the name of a part already

    def test_nothing_from_a_model_reaches_a_script_as_code(self):
        evil = 'x"]] game:GetService("HttpService") --[['
        p, _ = b.understood(evil, json.dumps(dict(name=evil, blocks=[B("sign", evil, text=evil), B("pickup", "Coin", gives=evil), B("npc", "Guide", says=[evil], label=evil)])))
        for (_, _, _), code in b.compiled(b.laid(p)[0]):
            strings = re.sub(r'"(?:\\.|[^"\\])*"|`[^`]*`|--[^\n]*', "", code)
            self.assertNotIn("HttpService", strings)
        with self.assertRaises(ValueError):
            b.read(b.blocks()["sign"].settings["text"], "rbxassetid://123")

    def test_a_plan_with_holes_is_mended_into_one_that_plays(self):
        p = plan([B("enemy", "Zombie", drops="Coins")])
        self.assertIn("tool", [u.kind for u in p.uses])
        p = plan([B("effect", "Bang", shake="yes"), B("door", "Gate", opens="signal")], links=[])
        self.assertTrue(p.uses[1]["opens"] == "near" and (p.links or p.uses[0]["every"]))
        p = plan([B("platforms", "Steps"), B("door", "Vault", needs="Keys", amount=2)], game=True)
        kinds = {u.kind for u in p.uses}
        self.assertTrue({"zone", "pickup"} <= kinds)
        self.assertIn("Keys", [u["gives"] for u in p.uses])
        self.assertEqual(plan([B("button", "Knob"), B("door", "Gate")], links=[["Knob", "Gate"]]).uses[1]["opens"], "signal")

    def test_coin_and_coins_are_one_number(self):
        p = plan([B("pickup", "Gold", gives="Coin"), B("door", "Gate", needs="coins", amount=3)])
        self.assertEqual({p.uses[0]["gives"], p.uses[1]["needs"]}, {"Coin"})

    def test_what_is_missing_is_said_and_only_a_line_of_the_build_proves_it_is_there(self):
        p = plan([B("door", "Gate", color="blue")], say="a blue door that sings on fridays")
        answers = ['PLAY it opens.\nMISSING "sings on fridays" | it only opens', "1. NO"]
        self.assertEqual(b.compared(lambda q: answers.pop(0), p), [("sings on fridays", "it only opens")])
        answers = ['MISSING "a blue door" | none', "1. L1 \"a blue door\""]
        self.assertEqual(b.proven(lambda q: "1. L9 \"a blue door\"", p, ["a blue door"]), set())       # a line that is not there proves nothing
        self.assertEqual(b.proven(lambda q: "1. L1 does not do that, so NO", p, ["a blue door"]), set())
        self.assertEqual(b.proven(lambda q: '1. L1 "a preview of the door"', p, ["a preview when he hovers"]), set())
        self.assertEqual(b.proven(lambda q: '1. L1 "a blue door"', p, ["show a preview of the door on hover"], strict=True), set())
        self.assertEqual(b.compared(lambda q: answers.pop(0), p), [])
        self.assertEqual([x for x, _ in b.holes(replace(p, text="a red door for 7 people"))], ["7", "red"])
        for text, there, gone in (("the shop door needs a sign", B("sign", "ShopSign"), ["door"]), ("a checkpoint after each obby section", B("checkpoint", "Post"), ["obby"]), ("a jump potion", B("boost", "JumpPotion", style="hidden"), ["potion"]), ("a trampoline that squishes", B("bouncer", "Tramp"), []), ("a lamp so players find the cave", B("prop", "Lantern", what="lamp"), [])):
            self.assertEqual([x for x, _ in b.absent(plan([there], say=text))], gone, text)
        circle, _ = b.laid(plan([B("checkpoint", "Pad", at="on Bridge"), B("mover", "Lift", at="after Pad"), B("platforms", "Bridge", at="after Lift")]))
        self.assertEqual([u.at for u in circle.uses], ["", "after ThePad", "after Lift"])
        made = w.Made(replace(w.Wish("x", "Gate"), left=("sings on fridays",), limits=()), verdicts=("",), plan=p)
        self.assertFalse(made.done)
        self.assertIn("sings on fridays", b.report(made))

    def test_what_cannot_be_heard_or_driven_here_is_never_done(self):
        for x in (B("door", "Gate", sound="creak"), B("vehicle", "Car"), B("sounds", "Tune", kind="music"), B("platforms", "Ice", kind="slippery"), B("saving", "Keep")):
            self.assertTrue(b.limits(plan([x], say="save it, with the sound of a creaky gate")), x)
        self.assertEqual(plan([B("door", "Gate", sound="creak")], say="a door").uses[0]["sound"], "none")      # he did not ask for one
        self.assertFalse(b.limits(plan([B("door", "Gate", sound="boom")])))

    def test_what_a_game_left_out_is_told(self):
        """A tag game without tagging was once called done: the model had ordered code for it, and nobody said that it was dropped."""
        answer = json.dumps(dict(name="Hunt", blocks=[B("pickup", "Coin"), B("quest", "Goal", counts="Coins", target=3)], links=[], code=[["the last runner wins", "count who is alive"]], cannot=[]))
        def ask(q):
            return "1. NO" if "Is this fulfilled by a line" in q else "PLAY he collects.\nOK" if "First write PLAY" in q else answer
        made, _ = b.planned(ask, "Make a game where players collect coins and the last runner wins", game=True)
        self.assertEqual(made.code, ())
        self.assertIn("the last runner wins", made.left)

    def test_the_scripts_are_his(self):
        for c in CASES:
            p, _ = b.laid(plan(c["blocks"], c.get("links", ())))
            for (kind, name, _), code in b.compiled(p):
                if kind != "build":
                    self.assertTrue(code.startswith("-- "), name)
                    self.assertNotRegex(code, r"(?i)terp|--if |--use |@[A-Z]+@|(?<![.:\w])(?:wait|spawn|delay)\(", name)
                    self.assertEqual(w.allowed(kind, name, code), [], name)

    def test_a_correction_moves_nothing_else(self):
        old, _ = b.laid(plan([B("door", "Gate"), B("pickup", "Coin"), B("sign", "Rules", at="next to Gate")]))
        new = replace(old, uses=(replace(old.uses[0], set=old.uses[0].set | dict(color="red", width=20)), *old.uses[1:], b.fresh("prop", "Seat", old, what="bench")))
        again, _ = b.laid(new, old)
        self.assertEqual([u.spot for u in again.uses[:3]], [u.spot for u in old.uses])
        self.assertNotIn(again.uses[3].spot, [u.spot for u in old.uses])


@unittest.skipUnless(luau(), "needs TERPPILOT_LUAU")
class Blocks(unittest.TestCase):
    """Each block with these settings does what it says, and its checks fail on an empty place and on a damaged build."""

    def test_every_block(self):
        with ThreadPoolExecutor(3) as pool:
            for c, bad in zip(CASES, pool.map(lambda c: played(plan(c["blocks"], c.get("links", ()))), CASES)):
                with self.subTest(c["blocks"]):
                    self.assertEqual(bad, [])

    def test_a_broken_block_is_caught(self):
        for block, old, new in ((B("door", "Gate", needs="Coins", amount=10), "return false", "return true"), (B("pickup", "Coin"), "+ WORTH", "+ 0"), (B("hazard", "Pool", damage=30), "TakeDamage(DAMAGE)", "TakeDamage(0)"), (B("shop", "Store", items=[dict(name="Boots", price=5, does="speed", to=30)]), "coins - item.price", "coins"),
                                (B("teleporter", "Warp"), "goal(back).Position", "heart.Position"), (B("checkpoint", "Post"), "body:PivotTo", "print"), (B("bouncer", "Tramp"), "speed, if", "10, if")):
            p, _ = b.laid(plan([block]))
            parts = tuple((k, c.replace(old, new) if k[0] != "build" else c) for k, c in b.compiled(p))
            self.assertNotEqual(parts, b.compiled(p), old)
            wish = w.Wish("x", p.name, demands=b.demands(p), limits=())
            r = w.Rehearsal(wish, parts, ours=True)
            self.assertTrue(any(r.played(r.tree()[0])[0]), (block, new))

    def test_luau_itself_finds_nothing(self):
        for c in CASES[::3]:
            p, _ = b.laid(plan(c["blocks"], c.get("links", ())))
            for (kind, name, _), code in b.compiled(p):
                self.assertEqual(w.analyzed(kind, name, code), [], name)


@unittest.skipUnless(luau(), "needs TERPPILOT_LUAU")
class Pairs(unittest.TestCase):
    """Any block that notices something sets off any that can be set off."""

    def test_every_pair(self):
        jobs = [(a, x) for a in OUT for x in IN if (a[0]["block"], x["block"]) not in APART]
        with ThreadPoolExecutor(3) as pool:
            for (a, x), bad in zip(jobs, pool.map(lambda j: played(plan([*j[0], j[1]], [[j[0][0]["name"], j[1]["name"]]]), " sets off "), jobs)):
                with self.subTest(f"{a[0]['name']} -> {x['name']}"):
                    self.assertEqual(bad, [])


GAMES = {
    "coal, iron, drill": dict(blocks=[B("button", "CoalRock", style="rock", text="Mine", gives="Coal", wait=1), B("button", "Smelter", style="furnace", text="Smelt", needs="Coal", takes="yes", gives="Iron"), B("button", "Stall", style="counter", text="Sell", needs="Iron", all="yes", gives="Coins", worth=5),
                                      B("shop", "DrillShop", items=[dict(name="Faster Drill", price=20, does="speed", to=24)])]),
    "gems, chest, bonus island": dict(blocks=[B("pickup", "Gem", style="gem", gives="Gems", count=6, glow="yes"), B("chest", "GemChest", needs="Gems", amount=5, takes="yes"), B("teleporter", "IslandGate", to="Island"), B("prop", "Island", what="tower")], links=[["GemChest", "IslandGate"]]),
    "keys, doors, coins": dict(blocks=[B("pickup", "DoorKey", style="key", gives="Keys", count=4, spread="scatter"), B("door", "VaultA", needs="Keys", takes="yes", opens="use"), B("door", "VaultB", needs="Keys", takes="yes", opens="use", at="next to VaultA"), B("pickup", "Coin", gives="Coins", at="behind VaultA"), B("leaderboard", "Ranks", shows="Coins")]),
    "survival": dict(blocks=[B("button", "OakTree", style="tree", text="Chop", gives="Wood"), B("button", "CraftTable", style="bench", needs="Wood", amount=3, takes="yes", text="Craft"), B("prop", "Camp", what="campfire"), B("timer", "Wave", seconds=30, again="yes", begins="once"), B("enemy", "Zombie", count=3, speed=5), B("tool", "Sword")],
                     links=[["CraftTable", "Camp"], ["Wave", "Zombie"]]),
    "obby": dict(blocks=[B("platforms", "First", count=5), B("platforms", "Second", count=3, kind="falls"), B("mover", "Ferry"), B("platforms", "Last", count=3, at="after Ferry"), B("checkpoint", "Flagpost", at="on Second"), B("hazard", "Lava", at="under First"), B("pickup", "Coin", at="on First"), B("timer", "Clock", seconds=300)]),
    "tycoon": dict(blocks=[B("machine", "Factory"), B("shop", "UpgradeShop", items=[dict(name="Boots", price=15, does="speed", to=22), dict(name="Trail", price=25, does="trail")]), B("leaderboard", "Ranks"), B("door", "OfficeDoor", needs="Coins", amount=10, takes="yes")]),
    "portal behind the chest": dict(blocks=[B("pickup", "Gem", gives="Gems", count=5), B("chest", "GemChest", needs="Gems", amount=5, takes="yes"), B("teleporter", "CaveGate", at="behind GemChest", to="BonusCave"), B("prop", "BonusCave", what="cave", at="after CaveGate"), B("quest", "GemQuest", counts="Gems", target=5, begins="signal")], links=[["GemChest", "CaveGate"], ["Gem", "GemQuest"]]),
    "coins that wait for the door": dict(blocks=[B("pickup", "DoorKey", style="key", gives="Keys", count=4), B("door", "Vault", needs="Keys", takes="yes", seconds=0), B("pickup", "Coin", gives="Coins", at="behind Vault", begins="signal")], links=[["Vault", "Coin"]]),
    "obby with everything on it": dict(blocks=[B("checkpoint", "Early", at="on First"), B("platforms", "First", count=5), B("hazard", "SpinBar", style="bar", moves="spins", at="after First"), B("boost", "FastZone", style="hidden", at="after SpinBar"), B("platforms", "Second", count=4, at="after FastZone"), B("checkpoint", "FinalFlag", at="on Second"), B("zone", "Finish", style="finish", at="on Second")]),
    "a start flag before the first jump": dict(blocks=[B("checkpoint", "StartFlag", at="on Steps"), B("platforms", "Steps", count=6, climb=1, at="after StartFlag"), B("hazard", "SpinBar", style="bar", moves="spins"), B("checkpoint", "EndFlag", at="on Steps")]),
    "platforms that vanish": dict(blocks=[B("platforms", "Start", count=3), B("mover", "Ferry"), B("platforms", "Ghosts", kind="blinks", back=3, count=4), B("platforms", "Last", count=2)]),
    "gems for a craft and a goal": dict(blocks=[B("pickup", "Gem", gives="Gems", count=8, back=0), B("button", "Table", style="bench", needs="Gems", amount=5, takes="yes"), B("boost", "Haste", to=30, seconds=6), B("quest", "Goal", counts="Gems", target=8)], links=[["Table", "Haste"]]),
    "chests that fill a backpack": dict(blocks=[B("chest", "Box"), B("quest", "Backpack", target=3, text="Backpack")], links=[["Box", "Backpack"]]),
    "quest": dict(blocks=[B("npc", "Elder", says=["Bring me 4 mushrooms"], needs="Mushrooms", amount=4, takes="yes", gives="Coins", worth=50), B("pickup", "Mushroom", style="fruit", gives="Mushrooms", count=6), B("shop", "Store", items=[dict(name="Potion", price=30, does="jump", to=15)])]),
}


@unittest.skipUnless(luau(), "needs TERPPILOT_LUAU")
class Games(unittest.TestCase):
    """A whole small game from the first step to the end, and nothing is given to the player."""

    def test_played_through(self):
        for name, g in GAMES.items():
            with self.subTest(name):
                made = b.assembled(plan(g["blocks"], g.get("links", ()), game=True))
                self.assertEqual([f"{list(d.steps)}: {v}" for d, v in zip(made.wish.demands, made.verdicts) if v] + list(made.faults), [])
                self.assertIn("nothing given", made.wish.demands[-1].want)
                self.assertFalse([x for x in made.wish.demands[-1].steps if x.startswith("set ")])

    def test_a_game_that_stops_halfway_is_caught(self):
        for name, old, new, why in (("coal, iron, drill", "(have - 1) * WORTH", "0", "me.Coins"), ("quest", "+ WORTH)", "+ 0)", "me."), ("obby", "SPOTS[i]", None, "cross First2")):
            p = b.mended(replace(plan(GAMES[name]["blocks"], GAMES[name].get("links", ()), game=True)))
            p, _ = b.laid(p)
            if new is None:                     # the second platform hangs far too high
                p = replace(p, uses=tuple(replace(u, spots=(u.spots[0], (u.spots[1][0], 60, u.spots[1][2]), *u.spots[2:])) if u.name == "First" else u for u in p.uses))
            parts = tuple((k, c.replace(old, new) if new and k[0] == "server" else c) for k, c in b.compiled(p))
            d, _ = w.demand("x", "x", b.Walk(p).run())
            r = w.Rehearsal(w.Wish("x", p.name, demands=(d,), limits=()), parts, ours=True)
            self.assertIn(why, r.played(r.tree()[0])[0][0], name)


if __name__ == "__main__":
    unittest.main()
