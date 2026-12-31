"""What things in a generated game look like: a few shapes each, in a box from -1 to 1, y down, facing right.

c x y r colour, e x y rx ry colour, r x y w h colour, p x,y x,y x,y colour, l x y x y width colour.
Colour 1 is the thing's own, 2 a darker and 3 a lighter one. @a @b are legs, @w wings, @t a tail.
The outline and the 3D figure are made from the same shapes.
"""
import difflib
import re

COLORS = 'red orange yellow green teal blue purple pink brown grey white black gold skin sky ink'.split()
HUES = dict(gray='grey', silver='grey', golden='gold', violet='purple', lilac='purple', cyan='teal', turquoise='teal', lime='green', navy='blue',
            crimson='red', scarlet='red', magenta='pink', beige='skin', tan='skin', cream='white', amber='gold', rainbow='pink', dark='black', silvery='grey')
EYE = 'c .58 -.34 .11 ink; c .62 -.38 .04 white'


def beast(ears='', tail='l -.7 .15 -1 -.25 .16 1 @t', more='', head='c .48 -.28 .45 1', snout='e .82 -.12 .2 .16 3; c .98 -.2 .08 ink', body='e -.1 .25 .66 .42 1; e -.02 .42 .42 .2 3'):
    return '; '.join(x for x in [tail, 'r -.6 .45 .24 .55 2 @a', 'r .24 .45 .24 .55 2 @b', body, 'r -.38 .5 .24 .5 1 @b', 'r .42 .5 .22 .5 1 @a', ears, head, snout, EYE, more] if x)


def person(hat='', more='', skin='skin', face='', legs='ink'):
    return '; '.join(x for x in [f'r -.32 .48 .26 .52 {legs} @a', f'r .06 .48 .26 .52 {legs} @b', 'r -.4 -.12 .8 .7 1', 'r -.4 .3 .8 .14 2', more, 'l -.08 .08 .34 .34 .2 2 @b',
                                 f'c .03 -.5 .43 {skin}', face or 'c .2 -.5 .075 ink; c .4 -.5 .06 ink', hat] if x)


def bird(beak='p .7,-.4 1.1,-.24 .7,-.1 orange', more='', legs='l -.1 .6 -.1 .98 .1 orange @a; l .16 .6 .16 .98 .1 orange @b'):
    return '; '.join(x for x in [legs, 'p -.5,.1 -1.05,-.15 -.9,.35 2 @t', 'e -.05 .18 .62 .5 1', 'e .08 .32 .36 .28 3', 'c .42 -.32 .38 1', beak, 'p -.3,0 .25,.05 -.25,.6 2 @w', 'c .52 -.38 .1 ink; c .55 -.41 .04 white', more] if x)


def fish(more=''):
    return 'p -.5,0 -1.05,-.5 -.9,0 -1.05,.5 2 @t; p -.2,-.3 .1,-.8 .35,-.3 2; e .08 0 .8 .48 1; e .1 .2 .55 .2 3; c .5 -.1 .13 white; c .54 -.1 .07 ink; l .1 .02 -.12 .2 .12 2' + ('; ' + more if more else '')


def bug(more='', body='e 0 .1 .75 .5 1'):
    return 'l -.4 .5 -.5 .95 .1 ink @a; l 0 .5 0 .95 .1 ink @b; l .4 .5 .5 .95 .1 ink @a; ' + body + '; c .66 -.05 .3 ink; c .76 -.1 .09 white; l .7 -.3 .85 -.7 .07 ink; ' + more


POINTS = 'p .12,-.5 .2,-1.02 .5,-.66 1; p .5,-.68 .76,-1.02 .84,-.48 1'
ROUND = 'c .18 -.68 .2 1; c .72 -.7 .19 1'
LONG = 'e .2 -.82 .13 .36 1; e .46 -.86 .13 .36 1; e .2 -.8 .06 .24 pink; e .46 -.84 .06 .24 pink'
WINGS = 'p -.35,.05 -.75,-.8 .1,-.35 .2,.05 2 @w'
FRUIT = 'l 0 -.6 .12 -.95 .14 brown; e .35 -.82 .25 .12 green'

# name: own colour, shapes, other words for it
LOOKS = {
    # heroes and foes
    'person': ('teal', person('p -.42,-.55 -.36,-.98 .1,-1.04 .48,-.72 .1,-.7 brown'), 'player hero character man woman explorer adventurer villager traveler friend keeper grandmother grandma grandfather grandpa librarian teacher doctor nurse worker colony'),
    'kid': ('orange', person('p -.44,-.6 -.3,-1 .3,-1 .46,-.66 red; l .3 -.66 .75 -.64 .12 red'), 'boy child student skater toddler delivery courier'),
    'girl': ('pink', person('e -.36 -.35 .2 .5 brown; p -.44,-.5 -.3,-1 .3,-1 .46,-.7 0,-.72 brown; c -.2 -.95 .13 1'), 'princess sister woman queen mermaid fairy'),
    'knight': ('grey', person('p -.46,-.4 -.4,-.95 .3,-.98 .48,-.62 .1,-.6 .1,-.3 grey; p -.2,-.95 -.6,-1.15 0,-1.1 red', 'l .4 .4 .95 -.25 .13 white'), 'warrior soldier paladin gladiator viking samurai prince king'),
    'wizard': ('purple', person('p -.6,-.68 .05,-1.3 .62,-.7 1; r -.62 -.76 1.26 .13 2; p -.1,-.3 .5,-.3 .3,.2 white', 'l .5 .9 .66 -.2 .1 brown; c .67 -.27 .15 gold'), 'witch mage sorcerer magician'),
    'ninja': ('black', person('', skin='1', face='r -.16 -.62 .6 .2 skin; c .12 -.52 .07 ink; c .34 -.52 .07 ink; l -.4 -.6 -.8 -.75 .12 red'), 'thief spy assassin'),
    'pirate': ('red', person('p -.86,-.98 -.45,-.86 0,-1.3 .5,-.86 .92,-.98 .66,-.62 -.6,-.62 ink; l -.58 -.64 .64 -.64 .07 gold; c .02 -.92 .15 white; c -.04 -.94 .04 ink; c .09 -.94 .04 ink; l -.14 -.72 .18 -.8 .05 white; l -.14 -.8 .18 -.72 .05 white', more='l -.4 .28 .4 .28 .1 ink; r -.08 .2 .18 .16 gold; l -.3 -.1 .3 .24 .1 gold', face='c .16 -.46 .14 ink; l -.38 -.62 .46 -.36 .05 ink; c .4 -.46 .06 ink; p -.3,-.3 .42,-.3 .3,-.04 .06,.04 -.18,-.06 ink; l .08 -.24 .28 -.24 .05 red'), 'captain sailor buccaneer'),
    'astronaut': ('white', person('c .05 -.5 .5 white; e .2 -.48 .3 .3 sky; c .28 -.56 .08 white', 'r -.62 -.05 .26 .6 grey', legs='grey'), 'spaceman cosmonaut'),
    'chef': ('white', person('r -.38 -.98 .8 .3 white; c -.25 -1 .22 white; c .06 -1.08 .25 white; c .34 -1 .2 white', 'r -.1 .1 .4 .46 red'), 'cook baker'),
    'farmer': ('blue', person('r -.65 -.82 1.34 .13 gold; p -.4,-.8 -.3,-1.12 .36,-1.12 .46,-.8 gold'), 'gardener cowboy ranger miner'),
    'elf': ('green', person('p -.46,-.62 -.5,-1.2 .46,-.68 1; c -.5 -1.2 .13 gold', 'l -.34 -.45 -.68 -.6 .12 skin'), 'gnome dwarf goblin leprechaun'),
    'zombie': ('green', person('p -.4,-.7 -.2,-1 .3,-.95 .4,-.75 ink', 'l .1 .1 .85 .05 .2 1', skin='green', face='c .18 -.52 .12 white; c .2 -.52 .05 ink; c .42 -.5 .08 red'), 'undead mummy ghoul orc troll ogre'),
    'robot': ('sky', 'r -.42 .5 .28 .5 grey @a; r .12 .5 .28 .5 grey @b; r -.5 -.1 1 .68 1; r -.24 .08 .46 .3 ink; c -.05 .22 .08 gold; l -.4 .1 -.72 .4 .18 grey @a; l .4 .1 .78 .35 .18 grey @b; r -.46 -.86 .96 .7 1; r -.2 -.7 .62 .36 ink; c .02 -.52 .1 teal; c .28 -.52 .1 teal; l 0 -.86 0 -1.12 .08 grey; c 0 -1.16 .11 red', 'android droid bot machine'),
    'guard': ('blue', person('r -.46 -.98 .92 .28 1; l .2 -.72 .75 -.7 .12 ink; c 0 -.84 .1 gold'), 'police cop enemy'),
    'cat': ('orange', beast(POINTS, 'p -.7,.3 -1.1,-.1 -1,-.65 -.85,-.6 -.9,-.1 -.6,.1 1 @t', 'l .8 -.1 1.1 -.2 .04 ink; l .8 -.05 1.1 .02 .04 ink; l .3 -.7 .36 -.5 .08 2; l .5 -.74 .5 -.52 .08 2'), 'kitten kitty lynx panther'),
    'dog': ('brown', beast('', more='e .2 -.25 .15 .34 2'), 'puppy hound wolfhound corgi'),
    'fox': ('orange', beast(POINTS, 'e -.88 .1 .36 .2 1 @t; e -1.08 .02 .16 .14 white @t', snout='p .7,-.3 1.1,-.12 .66,.08 white; c 1.05 -.14 .08 ink'), 'raccoon coyote'),
    'wolf': ('grey', beast(POINTS, 'e -.85 .25 .32 .16 1 @t', snout='p .7,-.35 1.12,-.1 .66,.1 3; c 1.06 -.14 .08 ink'), 'werewolf hyena'),
    'bear': ('brown', beast(ROUND, 'c -.75 .1 .16 1'), 'panda koala teddy gorilla sloth'),
    'bunny': ('white', beast(LONG, 'c -.76 .15 .2 white'), 'rabbit hare kangaroo'),
    'mouse': ('grey', beast('c .16 -.66 .27 1; c .16 -.66 .16 pink; c .7 -.7 .24 1; c .7 -.7 .14 pink', 'l -.7 .35 -1.15 .1 .08 pink @t', snout='p .8,-.32 1.12,-.14 .76,.04 1; c 1.08 -.15 .08 pink'), 'rat hamster'),
    'hedgehog': ('skin', beast('', '', 'c .3 -.55 .12 1', body='p -.95,.5 -.98,0 -.7,-.05 -.68,-.4 -.36,-.28 -.18,-.58 .06,-.3 .3,-.42 .42,.55 brown; e .05 .45 .5 .22 1', snout='p .75,-.3 1.12,-.1 .72,.06 1; c 1.08 -.12 .08 ink'), 'porcupine mole'),
    'squirrel': ('brown', beast(POINTS, 'e -.85 -.1 .28 .6 1 @t; e -.9 -.35 .16 .3 3 @t'), 'chipmunk beaver otter ferret'),
    'monkey': ('brown', beast('c .1 -.3 .2 3', 'p -.65,.3 -1.1,0 -1,-.6 -.8,-.55 -.92,0 -.55,.15 1 @t', head='c .48 -.28 .45 1; e .62 -.22 .28 .3 skin', snout='e .74 -.08 .16 .1 2'), 'ape chimp lemur'),
    'pig': ('pink', beast('p .15,-.55 .15,-.95 .45,-.66 2; p .55,-.68 .82,-.95 .84,-.5 2', 'l -.72 .1 -.95 -.05 .1 2 @t', snout='e .86 -.16 .17 .2 2; c .84 -.2 .04 ink; c .92 -.12 .04 ink'), 'piglet boar'),
    'cow': ('white', beast('l .2 -.65 .05 -.95 .12 skin; l .72 -.68 .9 -.95 .12 skin', 'l -.75 .1 -.95 .5 .08 ink @t', 'c -.35 .15 .2 ink; c .15 .3 .16 ink', snout='e .84 -.08 .22 .2 pink; c .84 -.1 .04 ink'), 'bull buffalo goat deer reindeer moose'),
    'sheep': ('white', beast('', '', body='c -.55 .2 .32 1; c -.2 .02 .36 1; c .15 .1 .34 1; c -.3 .4 .34 1; c .1 .42 .3 1', head='c .52 -.2 .36 skin; c .36 -.52 .22 1; c .58 -.58 .18 1', snout='e .78 -.08 .14 .12 skin'), 'lamb llama alpaca'),
    'horse': ('brown', beast(POINTS, 'p -.6,0 -1.05,.1 -.95,.75 -.7,.4 2 @t', 'p .05,-.75 .3,-.72 -.05,.1 -.25,0 2', snout='e .85 -.05 .26 .2 1; c .98 -.08 .05 ink'), 'pony donkey zebra camel'),
    'giraffe': ('gold', beast('', 'l -.72 .1 -.95 .45 .07 2 @t', 'l .42 .1 .55 -.95 .3 1; c -.4 .1 .12 brown; c -.05 .25 .13 brown; c .25 .1 .1 brown; c .46 -.25 .09 brown; c .52 -.6 .08 brown; l .5 -1.1 .46 -1.32 .07 brown; l .66 -1.1 .68 -1.32 .07 brown', head='e .68 -1.02 .3 .2 1', snout='e .9 -.96 .13 .12 3').replace(EYE, 'c .68 -1.08 .06 ink'), ''),
    'unicorn': ('white', beast(POINTS, 'p -.6,0 -1.05,.1 -.95,.75 -.7,.4 pink @t', 'p .05,-.75 .3,-.72 -.05,.1 -.25,0 pink; p .5,-.68 .78,-1.25 .7,-.6 gold', snout='e .85 -.05 .26 .2 1; c .98 -.08 .05 ink'), 'pegasus'),
    'lion': ('gold', beast('c .4 -.3 .62 brown', 'l -.7 .15 -1 -.2 .1 1 @t; c -1.02 -.25 .13 brown @t'), 'tiger leopard cheetah'),
    'elephant': ('grey', beast('', 'l -.72 .1 -.9 .4 .08 2 @t', 'e .18 -.25 .3 .4 2', snout='l .85 -.2 1 .4 .22 1; l .8 .1 1.1 0 .1 white'), 'mammoth rhino hippo'),
    'dragon': ('green', beast('p .1,-.55 0,-1.05 .4,-.7 gold; p .5,-.7 .6,-1.1 .8,-.6 gold', 'p -.5,.05 -1.15,-.15 -.95,.2 -.5,.5 1 @t; p -1.15,-.15 -1.2,-.45 -.95,-.15 red @t', WINGS, snout='e .86 -.12 .24 .18 1; c .98 -.2 .05 ink'), 'wyvern drake'),
    'dinosaur': ('green', beast('', 'p -.4,.05 -1.15,.35 -.4,.6 1 @t', 'p -.6,-.02 -.45,-.35 -.25,-.12 gold; p -.2,-.12 -.02,-.42 .15,-.1 gold; p .08,-.55 .1,-.9 .35,-.68 gold', snout='e .88 -.12 .3 .2 1; l .75 0 1.1 0 .06 ink'), 'dino trex raptor lizard gecko crocodile alligator chameleon'),
    'seal': ('grey', 'p -.75,.55 -1.1,.25 -1.05,.7 2 @t; e -.2 .5 .78 .3 1; e .3 .1 .42 .62 1; e .38 .3 .24 .4 3; p -.05,.5 -.4,.85 .1,.78 2 @w; c .42 -.48 .36 1; e .66 -.36 .24 .17 3; c .82 -.42 .07 ink; c .46 -.56 .07 ink; l .66 -.3 1 -.22 .03 ink; l .64 -.26 .94 -.1 .03 ink', 'sealion'),
    'walrus': ('brown', 'p -.75,.55 -1.1,.25 -1.05,.7 2 @t; e -.2 .45 .84 .4 1; e .3 .1 .5 .62 1; p -.05,.5 -.4,.85 .1,.78 2 @w; c .42 -.42 .4 1; c .52 -.18 .19 3; c .8 -.18 .19 3; p .46,-.1 .6,-.1 .52,.42 white; p .72,-.1 .86,-.1 .8,.42 white; c .68 -.32 .09 ink; c .36 -.52 .07 ink; c .66 -.54 .07 ink', ''),
    'turtle': ('green', beast('', 'l -.7 .4 -.95 .5 .14 1', body='e -.12 .2 .72 .5 2; e -.12 .1 .5 .3 3; r -.8 .36 1.35 .16 gold', head='c .68 -.1 .32 1', snout='', more='c .8 -.18 .09 ink'), 'tortoise armadillo'),
    'frog': ('green', 'e -.5 .7 .42 .22 2 @a; e .4 .78 .36 .16 2 @b; e 0 .3 .74 .56 1; e .1 .5 .46 .3 3; c -.2 -.32 .27 1; c .42 -.32 .27 1; c -.14 -.36 .16 white; c .48 -.36 .16 white; c -.1 -.36 .08 ink; c .52 -.36 .08 ink; l -.1 .16 .5 .16 .07 ink', 'toad newt'),
    'bird': ('sky', bird(), 'sparrow robin pigeon bluebird parrot toucan flapper'),
    'chick': ('yellow', bird('p .72,-.4 1,-.26 .72,-.14 orange'), 'chicken duckling hen rooster'),
    'duck': ('yellow', bird('e .86 -.22 .26 .1 orange'), 'goose swan'),
    'owl': ('brown', 'l -.25 .75 -.25 1 .13 orange @a; l .25 .75 .25 1 .13 orange @b; p -.62,-.5 -.58,-1 -.18,-.78 1; p .62,-.5 .58,-1 .18,-.78 1; e 0 .08 .72 .85 1; e 0 .4 .42 .44 3; p -.6,-.1 -.98,.45 -.5,.62 2; p .6,-.1 .98,.45 .5,.62 2; c -.29 -.33 .31 white; c .29 -.33 .31 white; c -.25 -.31 .15 ink; c .25 -.31 .15 ink; c -.2 -.37 .05 white; c .3 -.37 .05 white; p -.11,-.14 .11,-.14 0,.1 orange', ''),
    'crow': ('black', bird(more='c .52 -.38 .1 white; c .54 -.38 .05 ink'), 'raven vulture eagle hawk falcon'),
    'heron': ('sky', bird('p .72,-.42 1.35,-.2 .72,-.18 gold', 'l .25 -.65 -.1 -.85 .1 2'), 'stork flamingo crane pelican'),
    'seagull': ('white', bird(more='p -.3,0 .25,.05 -.25,.6 grey @w'), 'gull albatross'),
    'penguin': ('ink', 'e -.2 .92 .26 .12 orange @a; e .3 .92 .26 .12 orange @b; e 0 .15 .62 .78 1; e .14 .28 .44 .58 white; p -.45,-.1 -.95,.45 -.4,.4 1 @w; c .12 -.5 .42 1; e .26 -.44 .28 .24 white; p .5,-.5 .85,-.36 .5,-.26 orange; c .3 -.52 .08 ink', 'puffin'),
    'bat': ('purple', 'p 0,-.1 -.6,-.75 -1.15,-.1 -.8,.05 -.55,-.05 -.3,.25 1 @w; p 0,-.1 .6,-.75 1.15,-.1 .8,.05 .55,-.05 .3,.25 1 @w; c 0 .05 .42 2; p -.35,-.2 -.3,-.62 -.05,-.32 2; p .05,-.32 .3,-.62 .35,-.2 2; c -.12 0 .1 gold; c .18 0 .1 gold; p -.1,.25 .02,.45 .1,.25 white', 'vampire gargoyle'),
    'fish': ('orange', fish(), 'goldfish trout salmon minnow clownfish piranha'),
    'shark': ('grey', fish('p .2,.16 .7,.12 .62,.26 .26,.3 white; p -.1,-.4 .1,-1 .3,-.4 1'), 'whale dolphin barracuda orca'),
    'crab': ('red', 'l -.5 .5 -.8 .95 .12 2 @a; l .5 .5 .8 .95 .12 2 @b; l -.2 .6 -.3 .98 .12 2 @b; l .2 .6 .3 .98 .12 2 @a; l -.6 .2 -.95 -.25 .16 1; l .6 .2 .95 -.25 .16 1; c -.95 -.4 .24 1; c .95 -.4 .24 1; e 0 .3 .7 .42 1; c -.22 -.15 .15 white; c .22 -.15 .15 white; c -.2 -.15 .07 ink; c .24 -.15 .07 ink', 'lobster scorpion'),
    'octopus': ('purple', 'l -.5 .3 -.8 .95 .2 1 @a; l -.2 .4 -.3 .98 .2 1 @b; l .2 .4 .3 .98 .2 1 @a; l .5 .3 .8 .95 .2 1 @b; c 0 -.15 .7 1; c -.2 -.15 .17 white; c .32 -.15 .17 white; c -.15 -.15 .08 ink; c .37 -.15 .08 ink', 'squid jellyfish kraken'),
    'bee': ('gold', bug('e -.1 -.55 .34 .3 white @w; r -.35 -.32 .18 .84 ink; r .05 -.36 .18 .9 ink; p -.7,0 -1.05,.1 -.7,.25 ink'), 'wasp hornet bumblebee mosquito'),
    'fly': ('black', bug('e -.2 -.5 .4 .26 sky @w; c .66 -.08 .16 red', 'e -.1 .1 .6 .4 1'), 'gnat firefly dragonfly moth insect'),
    'butterfly': ('pink', 'p 0,0 -.3,-.95 -1,-.8 -.75,0 1 @w; p 0,0 .3,-.95 1,-.8 .75,0 1 @w; p 0,0 -.8,.15 -.6,.8 -.1,.5 3 @w; p 0,0 .8,.15 .6,.8 .1,.5 3 @w; e 0 .05 .1 .5 ink', ''),
    'ladybug': ('red', bug('c -.35 -.05 .13 ink; c .1 -.1 .13 ink; c -.1 .28 .12 ink; l -.6 0 .4 -.3 .05 ink'), 'beetle ladybird'),
    'spider': ('ink', 'l -.4 0 -.95 -.4 .09 1 @a; l .4 0 .95 -.4 .09 1 @b; l -.4 .2 -1 .3 .09 1 @b; l .4 .2 1 .3 .09 1 @a; l -.3 .4 -.8 .95 .09 1 @a; l .3 .4 .8 .95 .09 1 @b; c 0 .1 .55 1; c -.16 0 .13 red; c .2 0 .13 red', 'tarantula'),
    'snail': ('gold', 'e 0 .75 .85 .22 skin; l .65 .7 .85 .05 .18 skin; c .85 0 .1 ink; c -.15 .2 .55 1; c -.12 .22 .34 2; c -.1 .24 .15 1', 'slug worm caterpillar'),
    'ant': ('brown', bug('c -.05 .05 .28 2'), 'termite bug cockroach'),
    'snake': ('green', 'l -.95 .8 -.3 .8 .26 1; l -.35 .8 .1 .5 .26 1; l .05 .5 .35 -.1 .26 1; e .55 -.25 .4 .28 1; c .62 -.34 .09 ink; l .9 -.18 1.15 -.12 .05 red', 'serpent cobra eel'),
    'slime': ('green', 'p -.95,.95 -.8,.1 -.4,-.42 .2,-.5 .7,-.05 .95,.95 1; e -.3 -.1 .2 .12 3; c -.05 .25 .15 white; c .45 .25 .15 white; c 0 .27 .08 ink; c .5 .27 .08 ink; l .05 .6 .4 .6 .07 ink', 'blob goo jelly monster creature alien'),
    'ghost': ('white', 'p -.7,.95 -.72,-.3 -.4,-.85 .15,-.95 .6,-.6 .74,0 .74,.95 .45,.7 .2,.95 -.05,.7 -.35,.95 -.5,.72 1; e .05 -.25 .13 .2 ink; e .45 -.25 .13 .2 ink; e .26 .15 .12 .1 ink', 'spirit phantom spook specter'),
    'devil': ('red', 'r -.32 .5 .24 .5 2 @a; r .1 .5 .24 .5 2 @b; e 0 .3 .5 .42 1; p -.45,-.6 -.65,-1.15 -.1,-.85 gold; p .15,-.85 .7,-1.15 .5,-.6 gold; c .02 -.38 .52 1; p -.1,-.55 .2,-.38 -.08,-.3 white; p .25,-.38 .55,-.55 .5,-.3 white; l 0 -.08 .4 -.08 .08 ink; l .4 .3 .8 .1 .16 1 @b', 'demon imp villain boss giant golem'),
    'skeleton': ('white', person('', 'l -.3 .1 .3 .1 .06 ink; l -.3 .3 .3 .3 .06 ink', skin='white', face='c .1 -.52 .13 ink; c .42 -.52 .11 ink; l .1 -.24 .4 -.24 .07 ink', legs='white'), 'bones skull'),
    'hotdog': ('red', 'e 0 .22 .92 .38 skin; e 0 -.08 .98 .26 1; e 0 .4 .86 .24 brown; l -.7 -.1 -.42 -.2 .08 gold; l -.42 -.2 -.14 -.04 .08 gold; l -.14 -.04 .14 -.2 .08 gold; l .14 -.2 .42 -.04 .08 gold; l .42 -.04 .7 -.14 .08 gold', 'hotdogs sausage bratwurst'),
    'sushi': ('orange', 'r -.75 .1 1.5 .55 white; c -.75 .37 .27 white; c .75 .37 .27 white; e 0 -.08 .92 .32 1; l -.5 -.28 -.3 .06 .06 white; l -.1 -.34 .1 .06 .06 white; l .3 -.32 .5 .04 .06 white; r -.16 -.38 .32 1.05 black', ''),
    'couch': ('purple', 'r -.75 -.5 1.5 .8 2; r -.98 -.1 .34 .75 1; r .64 -.1 .34 .75 1; r -.66 .12 .64 .4 1; r .02 .12 .64 .4 1; r -.8 .65 .16 .2 brown; r .64 .65 .16 .2 brown', 'sofa settee'),
    'pineapple': ('gold', 'p -.1,-.4 -.6,-.85 -.2,-.7 0,-1.1 .2,-.7 .6,-.85 .1,-.4 green; e 0 .3 .5 .66 1; l -.34 0 .3 .72 .05 brown; l -.44 .3 .1 .9 .05 brown; l -.1 -.3 .44 .32 .05 brown; l .34 0 -.3 .72 .05 brown; l .44 .3 -.1 .9 .05 brown; l .1 -.3 -.44 .32 .05 brown', 'ananas'),
    'puck': ('black', 'r -.8 -.1 1.6 .4 1; e 0 .3 .8 .32 1; e 0 -.1 .8 .32 3', ''),
    'sled': ('red', 'r -.85 -.12 1.6 .2 1; l -.6 .08 -.6 .4 .1 2; l .45 .08 .45 .4 .1 2; l -.9 .46 .75 .46 .12 brown; l .75 .46 1.02 .1 .12 brown; l .6 -.12 1 .1 .08 brown; r -.7 -.08 .1 .12 3; r -.2 -.08 .1 .12 3; r .3 -.08 .1 .12 3', 'sledge sleigh toboggan bobsled'),
    'coral': ('pink', 'l 0 .95 0 -.1 .26 1; l 0 .5 -.55 .05 .2 1; l -.55 .05 -.6 -.55 .17 1; l 0 .25 .5 -.15 .2 1; l .5 -.15 .58 -.75 .17 1; l 0 -.1 -.15 -.8 .19 1; l .5 -.1 .85 -.3 .14 1; c -.6 -.6 .13 3; c .58 -.82 .13 3; c -.15 -.88 .14 3; c .88 -.34 .11 3; e 0 .95 .55 .14 2', 'reef seaweed'),
    'icicle': ('sky', 'p -.5,-1 .5,-1 .22,0 0,1.05 -.22,0 1; p -.24,-.9 -.02,-.9 -.06,.3 white; p .5,-1 .86,-1 .62,-.3 2; p -.5,-1 -.86,-1 -.66,-.45 2', 'icicles'),
    'snowball': ('white', 'c 0 0 .8 1; e .22 .3 .5 .36 sky; c -.12 -.12 .62 1; c -.34 -.34 .1 sky; c .1 -.5 .07 sky', 'snowballs'),
    'coconut': ('brown', 'c 0 0 .85 1; c -.26 -.3 .11 ink; c .16 -.38 .11 ink; c -.02 -.06 .11 ink; l -.7 .3 -.5 .5 .06 2; l .3 .55 .6 .4 .06 2; l -.2 .62 .05 .7 .06 2', 'coconuts'),
    'wheel': ('black', 'c 0 0 .95 1; c 0 0 .62 grey; c 0 0 .2 ink; l -.6 0 .6 0 .1 ink; l 0 -.6 0 .6 .1 ink', 'wheels tire tyre'),
    'popcorn': ('red', 'c -.36 -.42 .28 white; c .34 -.44 .28 white; c 0 -.6 .32 white; c -.12 -.3 .26 white; c .2 -.26 .24 white; p -.62,-.2 .62,-.2 .42,.9 -.42,.9 1; p -.34,-.2 -.12,-.2 -.1,.9 -.24,.9 white; p .12,-.2 .34,-.2 .24,.9 .1,.9 white', ''),
    'avocado': ('green', 'e 0 .28 .62 .64 2; e 0 -.4 .4 .5 2; e 0 .3 .48 .5 yellow; e 0 -.34 .27 .38 yellow; c 0 .34 .26 brown', 'avocados'),
    'snowman': ('white', 'c 0 .5 .5 1; c 0 -.2 .38 1; c 0 -.72 .28 1; p .1,-.72 .55,-.64 .1,-.58 orange; c .02 -.82 .05 ink; c .2 -.82 .05 ink; r -.3 -1.12 .6 .12 ink; r -.2 -1.4 .4 .32 ink', 'yeti'),
    # vehicles
    'car': ('red', 'p -.55,-.05 -.35,-.55 .35,-.55 .6,-.05 1; p -.4,-.08 -.27,-.42 -.03,-.42 -.03,-.08 sky; p .05,-.08 .05,-.42 .28,-.42 .45,-.08 sky; r -.98 -.08 1.96 .55 1; r .82 .05 .16 .18 gold; c -.52 .5 .27 ink; c -.52 .5 .12 grey; c .52 .5 .27 ink; c .52 .5 .12 grey', 'kart racer racecar taxi jeep buggy'),
    'truck': ('blue', 'r -.98 -.7 1.2 1.1 3; r .22 -.4 .74 .8 1; r .45 -.28 .36 .3 sky; c -.55 .5 .27 ink; c -.55 .5 .12 grey; c .55 .5 .27 ink; c .55 .5 .12 grey', 'van lorry cart wagon train'),
    'bus': ('yellow', 'r -1 -.72 2 1.2 1; r -.87 -.56 .33 .43 sky; r -.4 -.56 .33 .43 sky; r .07 -.56 .33 .43 sky; r .54 -.56 .34 .77 sky; c -.6 .48 .25 ink; c -.6 .48 .1 grey; c .6 .48 .25 ink; c .6 .48 .1 grey', 'coach minibus'),
    'tractor': ('green', 'r -.55 -.9 .75 .12 1; l -.45 -.8 -.45 -.1 .1 1; l .1 -.8 .1 -.1 .1 1; r -.6 -.2 1.45 .5 1; l .6 -.2 .6 -.65 .1 grey; c -.4 .35 .55 ink; c -.4 .35 .28 gold; c .62 .6 .32 ink; c .62 .6 .15 gold', 'mower digger bulldozer combine'),
    'boat': ('brown', 'l 0 .2 0 -1 .1 ink; p .08,-.95 .85,.1 .08,.1 white; p -.06,-.8 -.6,.1 -.06,.1 3; p -.95,.25 .95,.25 .62,.8 -.62,.8 1; r -.95 .22 1.9 .14 2', 'ship sailboat canoe raft submarine yacht'),
    'rocket': ('white', 'p -.55,.35 -.95,.85 -.35,.7 red; p .55,.35 .95,.85 .35,.7 red; p -.2,.8 0,1.2 .2,.8 gold @w; p -.42,.8 -.45,-.2 0,-1.1 .45,-.2 .42,.8 1; c 0 -.12 .22 sky; r -.42 .5 .84 .16 red', 'spaceship starship spacecraft shuttle missile'),
    'plane': ('white', 'p -.9,-.05 -1.05,-.6 -.7,-.6 -.4,-.05 red; e 0 .05 1 .3 1; c .55 -.05 .16 sky; p -.25,.1 -.55,.75 -.1,.75 .35,.1 2', 'airplane jet helicopter aeroplane'),
    'glider': ('orange', 'p -.35,0 -.9,-.9 .25,-.32 3; p -1,-.4 -.68,-.4 -.48,0 -.91,0 2; e 0 0 1 .16 1; p -.35,0 -.9,.94 .3,.08 1; l -.86 .9 .3 .08 .08 white', 'sailplane'),
    'ufo': ('grey', 'c 0 -.2 .45 sky; e 0 .15 1 .32 1; c -.55 .16 .1 gold; c 0 .22 .1 gold; c .55 .16 .1 gold', 'saucer mothership'),
    'balloon': ('red', 'l 0 .3 .05 1 .04 ink; e 0 -.3 .55 .68 1; p -.1,.36 .1,.36 0,.5 1; e -.2 -.55 .12 .2 3', 'bubble kite'),
    'ball': ('red', 'c 0 0 .95 1; e -.3 -.35 .28 .2 3; l -.9 .2 .9 .2 .14 2', 'marble orb sphere football soccer basketball'),
    # treasures, food, tools
    'coin': ('gold', 'c 0 0 .92 1; c 0 0 .64 3; r -.12 -.4 .24 .8 2', 'money dollar cash token penny treasure loot'),
    'gem': ('sky', 'p 0,.95 -.9,-.25 -.5,-.8 .5,-.8 .9,-.25 1; p -.5,-.8 .5,-.8 .3,-.25 -.3,-.25 3; p -.3,-.25 .3,-.25 0,.95 2', 'diamond jewel ruby emerald sapphire crystal crystals gemstone'),
    'star': ('gold', 'p 0,-1 .28,-.35 .98,-.3 .45,.15 .62,.85 0,.45 -.62,.85 -.45,.15 -.98,-.3 -.28,-.35 1; c -.1 -.1 .16 3', 'stardust sparkle comet'),
    'key': ('gold', 'c -.5 0 .42 1; c -.5 0 .18 ink; r -.15 -.13 1.1 .26 1; r .5 .1 .16 .32 1; r .78 .1 .16 .4 1', 'keycard'),
    'heart': ('red', 'c -.42 -.3 .48 1; c .42 -.3 .48 1; p -.86,-.08 .86,-.08 0,.95 1; e -.5 -.42 .16 .12 3', 'health life medkit bandage'),
    'apple': ('red', 'c -.25 .15 .62 1; c .25 .15 .62 1; e -.35 -.1 .15 .2 3; ' + FRUIT, 'cherry peach orange fruit berry blueberry raspberry plum'),
    'tomato': ('red', 'e 0 .12 .85 .75 1; e -.35 -.15 .18 .14 3; p 0,-.4 -.5,-.65 -.1,-.75 .1,-1 .15,-.72 .55,-.6 green', 'pepper'),
    'strawberry': ('red', 'p -.75,-.35 .75,-.35 .4,.5 0,.95 -.4,.5 1; c -.3 0 .07 gold; c .25 .05 .07 gold; c 0 .4 .07 gold; p -.6,-.35 -.3,-.75 0,-.45 .3,-.75 .6,-.35 green', ''),
    'banana': ('yellow', 'p -.85,-.55 -.5,.4 .3,.75 .95,.35 .85,.15 .3,.3 -.25,-.05 -.6,-.7 1; c -.72 -.65 .12 brown', ''),
    'carrot': ('orange', 'p -.35,-.4 .35,-.4 0,1 1; l -.15 0 .1 0 .06 2; l -.05 .35 .15 .35 .06 2; p 0,-.35 -.5,-.95 -.1,-.75 0,-1.05 .15,-.75 .5,-.95 green', 'vegetable radish turnip'),
    'acorn': ('brown', 'e 0 .3 .55 .65 skin; p -.75,-.1 -.55,-.5 .55,-.5 .75,-.1 1; l 0 -.5 .08 -.9 .14 1', 'nut nuts walnut seed seeds chestnut pinecone hazelnut'),
    'pumpkin': ('orange', 'e -.5 .15 .45 .65 1; e .5 .15 .45 .65 1; e 0 .15 .45 .72 3; l 0 -.5 .12 -.92 .18 green', 'melon watermelon squash'),
    'mushroom': ('red', 'r -.28 0 .56 .9 skin; p -.95,.1 -.75,-.5 -.25,-.85 .25,-.85 .75,-.5 .95,.1 1; c -.35 -.35 .17 white; c .3 -.45 .19 white; c .05 -.1 .12 white', 'toadstool shroom'),
    'cookie': ('skin', 'c 0 0 .95 1; c -.35 -.3 .17 brown; c .3 -.4 .14 brown; c .1 .15 .17 brown; c -.4 .35 .14 brown; c .5 .3 .15 brown', 'biscuit cracker crumb crumbs waffle pancake'),
    'cake': ('pink', 'r -.85 0 1.7 .85 skin; r -.85 -.25 1.7 .4 1; c -.55 .15 .17 1; c 0 .2 .17 1; c .55 .15 .17 1; r -.06 -.75 .12 .5 white; c 0 -.85 .12 gold', 'cupcake pie dessert muffin'),
    'candy': ('pink', 'p -.5,0 -1,-.45 -1,.45 2; p .5,0 1,-.45 1,.45 2; c 0 0 .6 1; l -.35 .3 .3 -.38 .15 white; l -.05 .5 .5 -.08 .13 white', 'jellybean bean sweet sweets gumdrop gumdrops lollipop chocolate marshmallow'),
    'pizza': ('gold', 'p -.9,-.6 .9,-.6 0,1 1; r -.95 -.8 1.9 .28 brown; c -.25 -.25 .17 red; c .3 -.2 .16 red; c 0 .3 .16 red', 'slice burger taco ingredient ingredients cheese'),
    'bread': ('orange', 'e 0 .15 .95 .6 1; e 0 .05 .8 .4 3; l -.45 -.15 -.3 .25 .1 2; l -.05 -.2 .1 .25 .1 2; l .35 -.15 .5 .25 .1 2', 'loaf toast bun baguette croissant sandwich'),
    'egg': ('white', 'e 0 .1 .68 .85 1; c -.2 -.1 .13 sky; c .25 .1 .14 pink; c -.05 .45 .12 gold', 'eggs'),
    'honey': ('gold', 'r -.6 -.45 1.2 1.3 1; r -.45 -.72 .9 .3 brown; r -.4 0 .8 .4 white; c 0 .2 .14 1', 'jar jam jars pot'),
    'cup': ('yellow', 'p -.62,-.5 .62,-.5 .45,.9 -.45,.9 1; e 0 -.5 .62 .14 3; l .15 -.45 .45 -1.05 .1 red; c -.25 .1 .13 white', 'lemonade juice glass drink coffee tea mug pitcher soda bottle milk'),
    'potion': ('purple', 'r -.2 -.95 .4 .5 sky; r -.28 -1 .56 .16 brown; c 0 .25 .68 sky; p -.66,.2 .66,.2 .45,.75 0,.92 -.45,.75 1; c -.2 .4 .1 3', 'elixir flask'),
    'bone': ('white', 'l -.6 0 .6 0 .36 1; c -.7 -.25 .25 1; c -.7 .25 .25 1; c .7 -.25 .25 1; c .7 .25 .25 1', ''),
    'feather': ('white', 'p -.7,.75 -.55,-.1 .1,-.75 .85,-.95 .6,-.2 .05,.4 1; l -.95 1 .5 -.6 .07 2', 'quill'),
    'leaf': ('green', 'p -.85,.6 -.7,-.4 .1,-.85 .9,-.85 .75,0 .1,.6 1; l -.95 .9 .6 -.6 .08 2', 'leaves herb clover grass'),
    'flower': ('pink', 'l 0 .2 0 1 .13 green; e .25 .72 .22 .1 green; c 0 -.65 .3 1; c .4 -.35 .3 1; c .25 .1 .3 1; c -.25 .1 .3 1; c -.4 -.35 .3 1; c 0 -.25 .26 gold', 'rose tulip daisy petal blossom'),
    'sun': ('gold', 'l 0 -1 0 1 .16 orange; l -1 0 1 0 .16 orange; l -.7 -.7 .7 .7 .16 orange; l .7 -.7 -.7 .7 .16 orange; c 0 0 .62 1; c -.2 -.1 .08 ink; c .2 -.1 .08 ink; l -.18 .2 .18 .2 .08 ink', 'sunrise sunset sunshine'),
    'sock': ('red', 'p -.4,-.95 .25,-.95 .3,.1 .9,.35 .85,.8 -.1,.85 -.5,.4 1; r -.45 -1 .75 .28 white; e .72 .58 .2 .22 white', 'socks stocking'),
    'sunflower': ('gold', 'l 0 .1 0 1 .15 green; e .3 .68 .26 .12 green; c 0 -.35 .66 1; c 0 -.35 .36 brown', ''),
    'plant': ('green', 'p -.5,.45 .5,.45 .36,1 -.36,1 orange; l 0 .5 0 -.4 .12 1; e -.36 -.1 .36 .17 1; e .36 -.3 .36 .17 1; c 0 -.62 .28 3', 'sprout sapling crop vine seedling garden stem'),
    'snowflake': ('sky', 'l -.9 0 .9 0 .16 1; l -.45 -.8 .45 .8 .16 1; l .45 -.8 -.45 .8 .16 1; c 0 0 .22 white', 'snow ice '),
    'lantern': ('gold', 'l 0 -.6 0 -1 .1 ink; r -.45 -.68 .9 .18 brown; r -.4 -.5 .8 1.1 1; e 0 .1 .22 .34 white; r -.5 .58 1 .2 brown', 'lamp light candle torch lightbulb'),
    'battery': ('green', 'r -.2 -.95 .4 .25 grey; r -.5 -.75 1 1.65 1; p .1,-.5 -.3,.15 0,.15 -.1,.65 .3,0 0,0 white', 'fuel energy cell can gas power oil'),
    'bolt': ('yellow', 'p .25,-1 -.6,.15 -.05,.15 -.3,1 .6,-.2 .08,-.2 1', 'lightning thunder electricity spark'),
    'gear': ('grey', 'r -.18 -1 .36 2 1; r -1 -.18 2 .36 1; p -.8,-.55 -.55,-.8 .8,.55 .55,.8 1; p .55,-.8 .8,-.55 -.55,.8 -.8,.55 1; c 0 0 .68 1; c 0 0 .28 ink', 'cog bolts screw part parts scrap  tire'),
    'book': ('blue', 'r -.75 -.85 1.5 1.7 1; r -.6 -.85 .12 1.7 2; r -.3 -.5 .85 .3 white; r .6 -.72 .12 1.45 white', 'scroll map page letter homework'),
    'letter': ('white', 'r -.9 -.6 1.8 1.2 1; p -.9,-.6 .9,-.6 0,.2 3; c 0 .05 .16 red', 'mail envelope message ticket paper newspaper'),
    'box': ('brown', 'r -.85 -.85 1.7 1.7 1; r -.2 -.85 .4 1.7 skin; r -.85 -.3 1.7 .16 2', 'parcel package present gift parcels cargo'),
    'crate': ('orange', 'r -.92 -.92 1.84 1.84 2; r -.68 -.68 1.36 1.36 1; l -.6 -.6 .6 .6 .2 2; l .6 -.6 -.6 .6 .2 2', 'barrel block cube brick'),
    'chest': ('brown', 'r -.9 -.1 1.8 .95 1; p -.9,-.1 -.8,-.65 .8,-.65 .9,-.1 2; r -.95 -.18 1.9 .16 gold; r -.16 -.25 .32 .42 gold', 'treasurechest vault safe'),
    'bomb': ('ink', 'c -.05 .2 .75 1; l .35 -.4 .6 -.8 .16 brown; c .65 -.9 .2 gold; e -.3 -.05 .16 .2 grey', 'mine dynamite grenade explosive'),
    'shield': ('blue', 'p -.8,-.8 0,-1 .8,-.8 .75,.2 0,1 -.75,.2 1; p -.5,-.55 0,-.7 0,.65 -.45,.05 3', 'armor'),
    'sword': ('grey', 'p -.12,.3 -.12,-.75 0,-1.05 .12,-.75 .12,.3 1; r -.45 .28 .9 .18 gold; r -.1 .45 .2 .5 brown', 'dagger knife spear blade'),
    'hammer': ('grey', 'l 0 1 0 -.3 .2 brown; r -.75 -.95 1.5 .7 1; r -.75 -.95 .3 .7 2', 'mallet gavel'),
    'pickaxe': ('grey', 'l 0 1 0 -.6 .17 brown; p -1.05,0 -.65,-.7 0,-.95 .65,-.7 1.05,0 .5,-.4 0,-.52 -.5,-.4 1', 'axe pick shovel hoe rake'),
    'broom': ('gold', 'l -.75 .95 .3 -.25 .13 brown; p .1,-.35 .42,-.05 1.05,-.5 .55,-1.05 1; l .2 -.28 .38 -.1 .13 red', 'broomstick mop brush paintbrush sweeper'),
    'skateboard': ('orange', 'r -1.05 -.2 2.1 .28 1; c -.6 .3 .24 ink; c .6 .3 .24 ink; c -.6 .3 .1 grey; c .6 .3 .1 grey', 'surfboard snowboard scooter board'),
    'bike': ('red', 'c -.62 .45 .48 ink; c -.62 .45 .32 grey; c .62 .45 .48 ink; c .62 .45 .32 grey; l -.62 .45 -.15 -.3 .13 1; l -.15 -.3 .45 -.3 .13 1; l .45 -.3 0 .45 .13 1; l -.62 .45 0 .45 .13 1; l .62 .45 .4 -.65 .13 1; l .3 -.68 .65 -.7 .12 ink; l -.35 -.45 .05 -.45 .16 ink', 'bicycle motorcycle motorbike'),
    'arrow': ('teal', 'r -.98 -.7 1.96 1.4 ink; p -.75,-.5 -.4,-.5 .1,0 -.4,.5 -.75,.5 -.25,0 1; p 0,-.5 .35,-.5 .85,0 .35,.5 0,.5 .5,0 1', 'booster boost turbo ramp'),
    'hay': ('gold', 'r -.95 -.55 1.9 1.3 1; l -.45 -.5 -.45 .7 .14 brown; l .45 -.5 .45 .7 .14 brown; l -.8 -.2 -.6 -.25 .06 2; l -.15 .1 .2 .05 .06 2; l .65 .3 .8 .25 .06 2; l -.2 -.3 .1 -.35 .06 2', 'bale haybale straw haystack'),
    'icecube': ('sky', 'r -.88 -.88 1.76 1.76 1; r -.62 -.62 1.24 1.24 3; l -.45 .1 .1 -.45 .13 white; l -.1 .35 .35 -.1 .1 white', ''),
    'hat': ('black', 'r -1 .25 2 .28 1; r -.58 -.75 1.16 1.05 1; r -.58 0 1.16 .22 red', 'cap helmet tophat beanie'),
    'crown': ('gold', 'p -.9,.65 -.95,-.6 -.45,0 0,-.85 .45,0 .95,-.6 .9,.65 1; c 0 .3 .14 red; c -.5 .35 .1 sky; c .5 .35 .1 sky', 'tiara'),
    'trophy': ('gold', 'e -.62 -.45 .3 .34 2; e .62 -.45 .3 .34 2; p -.6,-.9 .6,-.9 .4,.1 .1,.35 -.1,.35 -.4,.1 1; r -.12 .3 .24 .4 2; r -.5 .65 1 .3 brown', 'prize award medal'),
    'bell': ('gold', 'p -.75,.55 -.5,-.3 -.25,-.75 .25,-.75 .5,-.3 .75,.55 1; r -.85 .5 1.7 .2 2; c 0 .8 .18 brown; c 0 -.85 .15 1', 'alarm'),
    'corn': ('yellow', 'e 0 -.1 .42 .85 1; l -.2 -.4 .2 -.4 .07 2; l -.25 -.1 .25 -.1 .07 2; l -.2 .2 .2 .2 .07 2; p -.75,-.1 -.15,.35 0,1 -.5,.7 green; p .75,-.1 .15,.35 0,1 .5,.7 green', 'wheat grain'),
    'trash': ('grey', 'p -.7,.95 -.9,.2 -.35,-.45 .35,-.45 .9,.2 .7,.95 1; p -.35,-.45 -.45,-.9 0,-.7 .45,-.9 .35,-.45 2; l -.4 .2 -.3 .6 .08 3', 'garbage litter rubbish junk dirt dust'),
    'guitar': ('orange', 'c -.4 .45 .5 1; c 0 .1 .36 1; c -.2 .28 .17 ink; l .1 0 .8 -.75 .15 brown; r .7 -1 .3 .3 ink', 'violin instrument'),
    'camera': ('ink', 'r -.95 -.45 1.9 1.25 1; r -.4 -.75 .8 .35 1; c 0 .15 .45 grey; c 0 .15 .28 sky; c .7 -.2 .1 red', 'phone'),
    'wand': ('purple', 'l -.7 .9 .35 -.35 .16 1; p .4,-1 .52,-.6 .95,-.55 .6,-.28 .7,.12 .38,-.12 .05,.08 .18,-.3 -.12,-.58 .28,-.6 gold', 'staff'),
    'clock': ('white', 'c 0 0 .92 2; c 0 0 .72 1; l 0 0 0 -.5 .13 ink; l 0 0 .35 .15 .13 ink', 'hourglass time stopwatch watch'),
    'music': ('purple', 'e -.45 .6 .36 .26 1; e .55 .45 .36 .26 1; r -.2 -.85 .14 1.5 1; r .78 -.95 .14 1.45 1; p -.2,-.85 .92,-1 .92,-.68 -.2,-.52 1', 'song note notes tune'),
    'magnet': ('red', 'r -.85 -.8 .5 1.2 1; r .35 -.8 .5 1.2 1; e 0 .4 .85 .55 1; e 0 .3 .35 .3 ink; r -.85 -.95 .5 .35 white; r .35 -.95 .5 .35 white', ''),
    'boot': ('brown', 'r -.55 -.85 .75 1.3 1; p -.55,.35 .3,.15 .95,.5 .95,.8 -.55,.8 1; r -.6 .75 1.6 .2 2', 'boots shoe shoes spring'),
    'can': ('sky', 'r -.55 -.4 1.05 1.2 1; l .45 .5 1 -.35 .16 1; e 1 -.4 .18 .22 2; l -.55 -.2 -.9 .3 .14 2; l -.9 .3 -.5 .6 .14 2', 'watering wateringcan bucket hose'),
    'oven': ('grey', 'r -.9 -.9 1.8 1.8 1; r -.65 -.25 1.3 .9 ink; r -.5 -.1 1 .6 orange; c -.55 -.58 .13 red; c -.15 -.58 .13 ink; c .25 -.58 .13 ink; r -.65 -.38 1.3 .1 white', 'stove cooker factory machine fridge'),
    'umbrella': ('red', 'l 0 -.6 0 .8 .1 brown; l 0 .85 .25 .85 .1 brown; p -1,.05 -.7,-.6 0,-.95 .7,-.6 1,.05 .5,-.12 0,.05 -.5,-.12 1; p -.28,-.03 -.2,-.75 .2,-.75 .28,-.03 0,.05 white', 'parasol tent'),
    'cloud': ('white', 'c -.45 .2 .42 1; c .05 -.1 .55 1; c .52 .2 .4 1; r -.6 .2 1.25 .42 1', 'storm fog smoke pillow'),
    'raindrop': ('sky', 'c 0 .3 .58 1; p -.5,.05 0,-1 .5,.05 1; e -.2 .35 .12 .2 white', 'rain drop water droplet tear'),
    'fire': ('orange', 'p -.7,.6 -.75,-.1 -.35,-.35 -.2,-1 .3,-.4 .7,-.55 .75,.5 .3,.95 -.35,.95 1 @w; p -.35,.7 -.3,.1 0,-.3 .35,.2 .3,.8 gold @w', 'flame fireball lava ember bonfire campfire'),
    'moon': ('gold', 'c 0 0 .92 1; c -.3 -.25 .2 2; c .3 .2 .26 2; c .25 -.5 .13 2', 'planet mars earth'),
    'rock': ('grey', 'p -.95,.85 -.8,-.1 -.35,-.75 .3,-.8 .85,-.15 .95,.85 1; p -.35,-.75 .3,-.8 .15,-.2 -.45,-.1 3; l .3 .1 .55 .5 .08 2', 'stone boulder asteroid meteor meteorite asteroids rubble'),
    'spikes': ('red', 'p -.95,1 -.65,-.5 -.33,1 1; p -.33,1 0,-.7 .33,1 1; p .33,1 .65,-.5 .95,1 1; r -1 .85 2 .16 2', 'spike thorn thorns trap needle needles bramble brambles reeds hazard obstacle'),
    'cone': ('orange', 'p -.55,.75 -.12,-.9 .12,-.9 .55,.75 1; p -.4,.2 -.26,-.35 .26,-.35 .4,.2 white; r -.8 .7 1.6 .22 1', 'trafficcone barrier hurdle'),
    'cactus': ('green', 'l -.65 -.1 -.65 .35 .26 1; l -.65 .3 0 .3 .24 1; l .65 -.4 .65 .05 .26 1; l .65 0 0 0 .24 1; r -.26 -.95 .52 1.95 1; l -.05 -.6 -.05 .8 .06 3', ''),
    'saw': ('grey', 'p 0,-1 .3,-.6 .75,-.72 .68,-.25 1,0 .68,.25 .75,.72 .3,.6 0,1 -.3,.6 -.75,.72 -.68,.25 -1,0 -.68,-.25 -.75,-.72 -.3,-.6 1; c 0 0 .5 3; c 0 0 .16 ink', 'blade sawblade'),
    'hole': ('ink', 'e 0 0 1 .7 purple; e 0 0 .78 .52 1', 'pit blackhole portal vortex whirlpool puddle'),
    # places
    'log': ('brown', 'r -.95 -.42 1.9 .84 1; e .92 0 .2 .42 skin; e .92 0 .1 .2 1; l -.7 -.12 .3 -.12 .07 2; l -.5 .16 .5 .16 .07 2', 'logs trunk trunks beam'),
    'tree': ('green', 'r -.17 .3 .34 .7 brown; c 0 -.45 .52 1; c -.42 0 .42 1; c .42 0 .42 1; e -.15 -.6 .2 .14 3', 'oak pine forest wood branch branches bush hedge shrub'),
    'house': ('red', 'r -.75 -.1 1.5 1.08 skin; p -1,-.05 0,-1 1,-.05 1; r -.18 .4 .38 .58 brown; r .35 .15 .28 .28 sky; r -.62 .15 .28 .28 sky', 'cabin home hut cottage barn village shop store kennel burrow'),
    'castle': ('grey', 'r -.9 -.5 .5 1.5 1; r .4 -.5 .5 1.5 1; r -.5 -.15 1 1.15 3; r -.95 -.75 .2 .3 1; r -.55 -.75 .2 .3 1; r .35 -.75 .2 .3 1; r .75 -.75 .2 .3 1; r -.2 .4 .4 .6 brown; p -.1,-.7 -.1,-1.15 .4,-.95 red', 'tower fortress palace belltower lighthouse temple'),
    'flag': ('gold', 'l -.55 1 -.55 -1 .13 ink; p -.5,-.95 .8,-.55 -.5,-.1 1', 'finish checkpoint banner finishline savepoint'),
    'door': ('orange', 'r -.62 -.98 1.24 1.96 2; r -.46 -.82 .92 1.8 1; c .26 .1 .1 gold', 'exit gate doorway garage'),
    'portal': ('purple', 'e 0 0 .72 .98 gold; e 0 0 .55 .8 1; e .05 -.05 .32 .52 3; e .05 -.05 .14 .26 white', 'glow rift teleporter wormhole'),
    'nest': ('brown', 'e 0 .4 .95 .5 1; e 0 .18 .72 .22 2; e -.25 .05 .22 .28 white; e .22 .02 .22 .28 white', 'basket bed'),
    'sign': ('skin', 'r -.1 .1 .2 .9 brown; r -.85 -.75 1.7 .95 1; r -.6 -.5 1.2 .1 brown; r -.6 -.2 .8 .1 brown', 'post billboard'),
    'bush': ('green', 'c -.5 .3 .45 1; c .5 .3 .45 1; c 0 0 .55 1; r -.8 .3 1.6 .62 1; c -.2 -.1 .1 red; c .35 .2 .1 red', 'hedge shrub'),
    'table': ('brown', 'r -.7 -.1 .16 1.1 2; r .54 -.1 .16 1.1 2; r -1 -.35 2 .3 1', 'desk counter bench shelf chair'),
    'hoop': ('gold', 'e 0 0 .7 .95 1; e 0 0 .5 .74 ink; e 0 0 .46 .7 sky', 'hoops ring rings'),
    'net': ('white', 'l -.9 .9 .1 -.1 .13 brown; e .4 -.4 .55 .5 1; l .1 -.7 .7 -.1 .05 grey; l .7 -.7 .1 -.1 .05 grey', 'mitt glove hand paddle racket'),
    'rainbow': ('pink', 'p -1,.8 -.9,-.1 -.5,-.7 0,-.9 .5,-.7 .9,-.1 1,.8 red; p -.8,.8 -.7,0 -.4,-.5 0,-.68 .4,-.5 .7,0 .8,.8 gold; p -.6,.8 -.5,.1 -.3,-.28 0,-.44 .3,-.28 .5,.1 .6,.8 green; p -.4,.8 -.3,.2 0,-.18 .3,.2 .4,.8 blue; p -.2,.8 -.12,.35 0,.2 .12,.35 .2,.8 sky', ''),
    # asked for by name, and nothing else looks like them
    'submarine': ('yellow', 'p -.8,0 -1.15,-.4 -1.15,.6 -.8,.3 2; r -.2 -.75 .5 .5 1; l .15 -.7 .15 -1.05 .1 ink; l .15 -1.05 .42 -1.05 .1 ink; e 0 .15 .95 .5 1; c -.4 .1 .17 sky; c .08 .1 .17 sky; c .55 .1 .17 sky', 'uboat'),
    'jellyfish': ('pink', 'l -.5 0 -.6 .9 .12 2 @a; l -.18 .05 -.12 1 .12 2 @b; l .18 .05 .12 1 .12 2 @a; l .5 0 .6 .9 .12 2 @b; p -.85,.15 -.75,-.45 -.35,-.85 .35,-.85 .75,-.45 .85,.15 1; e -.25 -.5 .2 .14 3; c -.2 -.12 .08 ink; c .25 -.12 .08 ink', 'medusa'),
    'shell': ('skin', 'p -.25,.75 -.95,-.1 -.7,-.6 -.25,-.85 .25,-.85 .7,-.6 .95,-.1 .25,.75 1; l 0 .6 0 -.65 .07 2; l -.12 .6 -.5 -.45 .07 2; l .12 .6 .5 -.45 .07 2; r -.35 .65 .7 .25 2', 'seashell shells seashells clam conch oyster scallop'),
    'pearl': ('white', 'c 0 0 .8 1; e .1 .3 .5 .34 sky; c -.28 -.28 .2 white', 'pearls'),
    'bubble': ('sky', 'c 0 0 .92 1; c .08 .08 .72 3; e -.4 -.42 .2 .13 white; c .4 .4 .09 white', 'bubbles soapbubble'),
    'mailbox': ('blue', 'r -.12 .15 .24 .85 brown; p -.8,.25 -.8,-.35 -.5,-.7 .5,-.7 .8,-.35 .8,.25 1; r -.5 -.28 .75 .14 ink; l .8 -.1 .8 -.75 .1 red; r .8 -.8 .3 .22 red', 'postbox letterbox mailboxes'),
    'windmill': ('white', 'p -.42,1 -.25,-.3 .25,-.3 .42,1 1; r -.12 .55 .24 .45 brown; p -.32,-.28 0,-.65 .32,-.28 red; l -.75 -1 .75 .35 .17 skin; l .75 -1 -.75 .35 .17 skin; c 0 -.32 .12 brown', 'mill turbine'),
    'scarecrow': ('orange', 'l 0 1 0 0 .16 brown; l -.95 -.02 .95 -.02 .2 skin; p -.5,-.15 .5,-.15 .42,.6 -.42,.6 1; r -.18 .15 .3 .22 blue; c 0 -.45 .36 skin; c -.13 -.48 .06 ink; c .13 -.48 .06 ink; l -.15 -.28 .15 -.28 .06 ink; p -.62,-.68 .62,-.68 .25,-.8 .1,-1.15 -.2,-1.1 -.28,-.8 gold', 'strawman'),
    'lighthouse': ('red', 'p -.5,1 -.3,-.4 .3,-.4 .5,1 white; p -.45,.7 -.4,.35 .4,.35 .45,.7 1; p -.36,.05 -.32,-.25 .32,-.25 .36,.05 1; r -.42 -.5 .84 .13 ink; r -.24 -.82 .48 .34 gold; p -.36,-.8 0,-1.1 .36,-.8 1', 'beacon'),
    'cheese': ('gold', 'p -.95,.1 .6,-.6 .95,.1 3; r -.95 .1 1.9 .65 1; c -.5 .4 .15 2; c .15 .5 .12 2; c .6 .32 .15 2; c .4 -.15 .1 2', 'cheddar'),
    'croissant': ('orange', 'p -1,.55 -.85,-.15 -.4,-.6 .4,-.6 .85,-.15 1,.55 .6,.3 .3,.05 -.3,.05 -.6,.3 1; l -.45 -.5 -.35 .02 .08 2; l 0 -.55 0 .02 .08 2; l .45 -.5 .35 .02 .08 2; l -.8 -.1 -.55 .2 .08 2; l .8 -.1 .55 .2 .08 2', 'pastry'),
    'barrel': ('brown', 'p -.62,-.9 .62,-.9 .85,0 .62,.9 -.62,.9 -.85,0 1; r -.75 -.6 1.5 .16 grey; r -.75 .44 1.5 .16 grey; l -.25 -.38 -.25 .38 .06 2; l .25 -.38 .25 .38 .06 2', 'keg cask barrels'),
    'pan': ('grey', 'l .5 0 1.15 0 .2 brown; e -.25 .05 .78 .5 1; e -.25 0 .6 .35 ink; e -.35 -.02 .16 .08 orange; e -.05 .06 .12 .06 orange', 'skillet wok fryingpan pans'),
    'puddle': ('blue', 'e 0 .1 1 .5 1; e .1 .02 .7 .3 3; e -.35 -.05 .2 .08 white', 'puddles pond'),
    'paperplane': ('white', 'p -.95,-.45 1.05,-.15 -.25,.2 1; p -.25,.2 1.05,-.15 -.05,.7 2; p -.95,-.45 -.25,.2 -.5,.45 3', 'paperairplane'),
    'planet': ('purple', 'c 0 0 .68 1; e -.2 -.25 .2 .14 3; c .28 .25 .13 2; l -1.05 .3 1.05 -.3 .13 gold', 'saturn jupiter mars planets'),
    'spaceship': ('white', 'p -.5,.35 -.95,.8 -.3,.7 blue; p .5,.35 .95,.8 .3,.7 blue; p -.15,.75 0,1.15 .15,.75 orange @w; p -.38,.75 -.4,-.2 0,-1.05 .4,-.2 .38,.75 1; e 0 -.25 .2 .3 sky; r -.38 .45 .76 .13 blue', ''),
    'bucket': ('grey', 'p -.7,-.45 .7,-.45 .5,.9 -.5,.9 1; e 0 -.45 .7 .18 sky; l -.65 -.5 -.3 -1 .08 ink; l -.3 -1 .3 -1 .08 ink; l .3 -1 .65 -.5 .08 ink', 'pail'),
    'orange': ('orange', 'c 0 .08 .82 1; e -.3 -.2 .2 .14 3; e .25 -.82 .26 .13 green; l 0 -.65 0 -.9 .1 brown', 'lemon lime peach mandarin'),
    'grape': ('purple', 'l 0 -.6 .1 -1 .12 brown; c -.45 -.4 .3 1; c .05 -.45 .3 1; c .5 -.4 .3 1; c -.22 .05 .3 1; c .28 .05 .3 1; c .03 .5 .3 1; c -.5 -.5 .08 3; c 0 -.55 .08 3', 'grapes berries'),
    'wheat': ('gold', 'l 0 1 0 -.7 .1 2; e -.25 -.05 .13 .26 1; e .25 -.05 .13 .26 1; e -.25 -.42 .13 .26 1; e .25 -.42 .13 .26 1; e 0 -.8 .14 .28 1; e -.22 .32 .13 .24 1; e .22 .32 .13 .24 1', 'barley rice grain oats'),
    'drum': ('red', 'r -.8 -.35 1.6 1 1; e 0 .65 .8 .25 1; e 0 -.35 .8 .28 white; l -.7 -.1 -.3 .7 .07 gold; l -.3 .7 .1 -.05 .07 gold; l .1 -.05 .5 .7 .07 gold; l .5 .7 .78 -.1 .07 gold; l -.2 -.5 -.8 -1 .1 brown; l .2 -.5 .8 -1 .1 brown', 'drums'),
    'finishflag': ('white', 'l -.65 1 -.65 -1 .13 brown; r -.6 -.95 1.5 .96 1; r -.6 -.95 .3 .32 ink; r 0 -.95 .3 .32 ink; r .6 -.95 .3 .32 ink; r -.3 -.63 .3 .32 ink; r .3 -.63 .3 .32 ink; r -.6 -.31 .3 .32 ink; r 0 -.31 .3 .32 ink; r .6 -.31 .3 .32 ink', 'finish finishline checkered chequered'),
    'map': ('skin', 'p -.95,-.6 -.35,-.75 .3,-.55 .95,-.72 .95,.62 .3,.76 -.35,.58 -.95,.74 1; l -.35 -.72 -.35 .56 .05 2; l .3 -.54 .3 .74 .05 2; l -.72 .4 -.5 .12 .09 brown; l -.36 .02 -.12 .12 .09 brown; l .02 .06 .2 -.1 .09 brown; l .42 -.34 .74 -.02 .13 red; l .74 -.34 .42 -.02 .13 red', 'maps chart scroll'),
    'skyscraper': ('purple', 'r -.5 -.98 1 1.96 1; r -.38 -.84 .2 .16 gold; r -.1 -.84 .2 .16 teal; r .18 -.84 .2 .16 gold; r -.38 -.56 .2 .16 pink; r -.1 -.56 .2 .16 gold; r .18 -.56 .2 .16 teal; r -.38 -.28 .2 .16 gold; r -.1 -.28 .2 .16 gold; r .18 -.28 .2 .16 pink; r -.38 0 .2 .16 teal; r -.1 0 .2 .16 pink; r .18 0 .2 .16 gold; r -.38 .28 .2 .16 gold; r -.1 .28 .2 .16 gold; r .18 .28 .2 .16 teal; r -.16 .62 .32 .36 ink', 'skyscrapers building buildings'),
    'turret': ('grey', 'p -.85,1 -.6,.35 .6,.35 .85,1 2; e -.05 .1 .55 .5 1; r .25 -.18 .85 .36 1; r .95 -.27 .18 .54 ink; c -.08 .02 .18 red; l -.45 .7 .45 .7 .06 3', 'turrets cannon cannons sentry gun cannonball'),
    'drone': ('grey', 'l -.7 -.3 .7 -.3 .12 2; e -.72 -.5 .42 .09 3 @w; e .72 -.5 .42 .09 3 @w; l -.72 -.5 -.72 -.2 .09 ink; l .72 -.5 .72 -.2 .09 ink; e 0 0 .5 .38 1; c .12 .04 .18 red; c .15 0 .06 white; l -.3 .3 -.45 .62 .08 2; l .3 .3 .45 .62 .08 2', 'drones quadcopter'),
    'igloo': ('sky', 'p -1,.8 -.95,.2 -.6,-.4 0,-.65 .6,-.4 .95,.2 1,.8 white; l -.9 .1 .9 .1 .05 1; l -.7 -.28 .7 -.28 .05 1; l -.45 -.5 -.45 -.28 .05 1; l .3 -.58 .3 -.28 .05 1; l -.1 -.28 -.1 .1 .05 1; l .62 -.28 .62 .1 .05 1; p -.38,.8 -.36,.3 0,.08 .36,.3 .38,.8 ink', 'igloos iglu'),
    'shuriken': ('grey', 'p 0,-1 .24,-.24 1,0 .24,.24 0,1 -.24,.24 -1,0 -.24,-.24 1; c 0 0 .2 ink; l 0 -.8 0 -.35 .05 3; l .8 0 .35 0 .05 3; l 0 .8 0 .35 .05 3; l -.8 0 -.35 0 .05 3', 'shurikens throwingstar'),
    'yarn': ('pink', 'c -.05 0 .78 1; l -.6 -.35 .4 .5 .06 3; l -.7 -.05 .15 .68 .06 3; l -.35 -.6 .62 .2 .06 3; l -.5 .5 .45 -.5 .06 2; l -.2 .7 .65 -.1 .06 2; l .5 .55 1 .8 .08 1', 'wool yarnball'),
    'sprinkler': ('green', 'l 0 .95 0 0 .16 grey; r -.4 -.2 .8 .24 1; l -.35 -.25 -.9 -.8 .07 sky; l .35 -.25 .9 -.8 .07 sky; l -.12 -.25 -.3 -.95 .07 sky; l .12 -.25 .3 -.95 .07 sky; r -.45 .8 .9 .18 2', 'sprinklers hose fountain'),
    'tank': ('green', 'r -.95 .25 1.9 .55 2; c -.65 .55 .2 ink; c -.2 .55 .2 ink; c .25 .55 .2 ink; c .68 .55 .2 ink; r -.75 -.1 1.45 .4 1; e -.05 -.2 .42 .32 1; r .25 -.34 .8 .18 1', 'tanks'),
    'earth': ('blue', 'c 0 0 .95 1; e -.35 -.3 .34 .28 green; e .4 -.05 .26 .42 green; e -.2 .5 .3 .18 green; e -.05 -.85 .3 .08 white; e .05 .87 .26 .06 white', 'globe'),
    'slug': ('brown', 'p -1.05,.8 -.75,.35 -.2,.1 .35,.05 .55,-.45 .9,-.45 .95,.2 .8,.8 1; e -.1 .62 .75 .16 3; l .62 -.4 .5 -.95 .09 1; l .82 -.4 .95 -.95 .09 1; c .5 -.98 .12 1; c .95 -.98 .12 1; c .5 -.98 .05 ink; c .95 -.98 .05 ink', 'slugs caterpillar worm'),
    'wave': ('blue', 'p -1.05,.95 -1,.1 -.6,-.55 0,-.85 .6,-.75 .95,-.3 .55,-.4 .2,-.2 .2,.2 .55,.55 1.05,.95 1; p -.75,.95 -.55,.15 -.15,-.3 -.1,.35 .2,.95 3; c .62 -.72 .16 white; c .9 -.42 .13 white; c .3 -.84 .14 white', 'waves tsunami surf'),
    'teapot': ('sky', 'l .6 .1 1.05 -.35 .22 1; l -.65 -.15 -1 0 .13 2; l -1 0 -.65 .4 .13 2; e 0 .2 .75 .62 1; e 0 -.38 .42 .14 2; c 0 -.6 .14 gold; e -.25 0 .18 .13 3', 'kettle'),
    'drop': ('sky', 'p 0,-1 -.5,.1 .5,.1 1; c 0 .32 .56 1; e -.2 .3 .12 .24 white', 'raindrop raindrops droplet tear dew drops'),
    'broccoli': ('green', 'p -.22,.05 .22,.05 .3,.95 -.3,.95 3; l 0 .3 -.4 0 .16 3; l 0 .3 .4 0 .16 3; c -.48 -.15 .4 1; c .48 -.15 .4 1; c 0 -.45 .48 1; c -.15 -.55 .13 3; c -.55 -.2 .1 3; c .5 -.25 .11 3; c .2 -.3 .1 2', 'cauliflower brussels'),
    'olive': ('green', 'e 0 .08 .62 .78 1; c 0 -.48 .2 red; e -.26 -.05 .1 .2 white', 'olives pea peas pickle'),
    'potato': ('brown', 'e 0 .1 .88 .64 1; c -.4 0 .08 2; c .3 .28 .09 2; c .12 -.22 .07 2; c -.1 .4 .06 2; e -.3 -.22 .2 .09 3', 'potatoes meatball nugget dumpling'),
    'scarf': ('red', 'p .1,-.3 .55,-.35 .75,.8 .28,.9 1; r -.8 -.7 1.6 .5 1; l .2 .62 .72 .52 .1 white; l -.4 -.68 -.4 -.22 .1 white; l 0 -.68 0 -.22 .1 white; l .4 -.68 .4 -.22 .1 white', 'shawl blanket towel ribbon'),
    'locker': ('sky', 'r -.55 -.98 1.1 1.96 1; r -.42 -.85 .84 1.7 3; l -.25 -.6 .25 -.6 .08 2; l -.25 -.42 .25 -.42 .08 2; c .28 .15 .1 gold', 'lockers fridge refrigerator cabinet cupboard wardrobe'),
    'ladder': ('brown', 'l -.42 -.98 -.42 .98 .16 1; l .42 -.98 .42 .98 .16 1; l -.42 -.6 .42 -.6 .13 3; l -.42 -.15 .42 -.15 .13 3; l -.42 .3 .42 .3 .13 3; l -.42 .72 .42 .72 .13 3', 'ladders scaffold'),
    'pencil': ('gold', 'p -.95,.95 -.75,.35 -.35,.75 skin; p -.95,.95 -.88,.74 -.74,.88 ink; p -.75,.35 .45,-.85 .85,-.45 -.35,.75 1; p .45,-.85 .62,-1 1,-.62 .85,-.45 pink', 'pencils pen crayon marker eraser chalk'),
    'computer': ('grey', 'r -.85 -.85 1.7 1.15 1; r -.7 -.7 1.4 .85 sky; p -.95,.4 .95,.4 1.05,.85 -1.05,.85 2; l -.7 .55 .7 .55 .08 3', 'computers laptop monitor keyboard television tv server'),
    'gamepad': ('grey', 'e -.5 .25 .5 .55 1; e .5 .25 .5 .55 1; r -.55 -.3 1.1 .7 1; r -.62 0 .36 .12 ink; r -.5 -.12 .12 .36 ink; c .42 -.05 .1 red; c .62 .12 .1 gold; c .4 .25 .1 sky', 'controller controllers joystick console'),
    'microphone': ('grey', 'r -.13 0 .26 .95 ink; c 0 -.42 .52 1; l -.45 -.42 .45 -.42 .07 2; l -.35 -.68 .35 -.68 .06 2; l -.35 -.16 .35 -.16 .06 2; r -.3 .02 .6 .16 gold', 'mic mics microphones'),
    'volcano': ('brown', 'p -1,.95 -.32,-.45 .32,-.45 1,.95 1; p -.32,-.45 .32,-.45 .22,.05 .05,-.1 -.05,.25 -.2,-.05 orange; c -.05 -.72 .2 grey; c .2 -.88 .16 grey', 'volcanoes crater'),
    'icecream': ('pink', 'p -.42,.05 .42,.05 0,1 skin; l -.22 .2 .08 .75 .05 brown; l .22 .2 -.08 .75 .05 brown; c 0 -.3 .5 1; c -.18 -.45 .12 white; c .12 -.82 .13 red', 'icecreams sundae gelato popsicle'),
    'donut': ('pink', 'c 0 .05 .9 skin; c 0 0 .82 1; c 0 0 .3 ink; l -.5 -.3 -.35 -.45 .09 white; l .35 -.55 .5 -.4 .09 gold; l .6 .1 .6 .3 .09 sky; l -.6 .2 -.45 .35 .09 gold; l 0 .55 .2 .5 .09 white; l -.05 -.6 .12 -.65 .09 sky', 'donuts doughnut doughnuts bagel'),
    'vacuum': ('sky', 'l .3 .3 .9 -.95 .13 grey; e -.05 .55 .85 .35 1; e -.05 .42 .6 .2 3; c -.05 .42 .12 ink; r -.85 .8 1.6 .14 2', 'hoover roomba'),
}
ALIAS = {word: name for name, (_, _, more) in LOOKS.items() for word in [*more.split(), name]}
ALIAS.update({name: name for name in LOOKS})
ALIAS.update(rooftop='skyscraper', rooftops='skyscraper', roof='skyscraper', roofs='skyscraper', torpedo='rocket', missile='rocket', laser='bolt', lasers='bolt', plasma='bolt', sprinkle='candy', sprinkles='candy', dune='rock', satellite='ufo', seahorse='fish', backpack='box', santa='elf', web='net', headset='gear')


def singular(word):
    """For looking up a figure: a word the list knows as it is stays so."""
    return word if word in ALIAS else stem(word)


def stem(word):
    """For comparing words: logs and log are the same thing."""
    if len(word) < 4:
        return word
    if word[-1] == 's' and (word[:-1] in ALIAS or word[:-1] in LOOKS):
        return word[:-1]                    # waves are no waf
    for end, other in (('ies', 'y'), ('ves', 'f'), ('ses', 's'), ('xes', 'x'), ('ches', 'ch'), ('shes', 'sh'), ('oes', 'o'), ('s', '')):
        if word.endswith(end) and not word.endswith('ss'):
            return word[:-len(end)] + other
    return word


PHRASES = {'music note': 'music', 'musical note': 'music', 'hot dog': 'hotdog', 'checkered flag': 'finishflag', 'chequered flag': 'finishflag', 'finish flag': 'finishflag', 'finish line': 'finishflag', 'boost pad': 'arrow', 'speed pad': 'arrow', 'lily pad': 'leaf', 'lilypad': 'leaf', 'oil slick': 'hole', 'slick': 'hole', 'ice block': 'icecube', 'ice cube': 'icecube', 'fuel can': 'battery', 'gas can': 'battery', 'oil can': 'battery', 'jerry can': 'battery', 'soda can': 'cup', 'flower pot': 'plant', 'honey pot': 'honey', 'treasure map': 'map', 'ice cream': 'icecream', 'paper airplane': 'paperplane', 'paper plane': 'paperplane', 'paper aeroplane': 'paperplane', 'hot pan': 'pan', 'space mine': 'bomb', 'fire fly': 'fly', 'black hole': 'hole', 'space ship': 'rocket'}


def known(words):
    """The figure these words mean, or None. The last noun counts most: a "space snail" is a snail."""
    text = ' '.join(singular(w) for w in re.findall(r'[a-z]+', str(words).casefold()))
    for phrase, figure in PHRASES.items():
        if phrase in text:
            return figure
    for word in reversed(text.split()):
        if found := ALIAS.get(word) or ALIAS.get(singular(word)):
            return found
    return None


def color(word, default):
    word = str(word or '').casefold().strip()
    word = HUES.get(word, word)
    if word in COLORS:
        return word
    near = difflib.get_close_matches(word, COLORS, 1, .75)
    return near[0] if near else default


VAGUE = {'boss', 'enemy', 'monster', 'creature', 'player', 'hero', 'character', 'friend', 'guard', 'treasure', 'item', 'food', 'pet', 'animal'}


def look(like, name='', tint='', fallback='star'):
    """(figure, colour) for what the plan says, or for the name itself when that is a figure."""
    last = re.findall(r'[a-z]+', str(name).casefold())[-1:]
    vague = last and last[0] in VAGUE and known(like)            # "the boss" says nothing about how it looks
    shaped = re.search(r'([a-z]+)[ -](?:shaped|like)\b', str(name).casefold())
    figure = vague or shaped and known(shaped[1]) or next((f for p, f in PHRASES.items() if p in ' '.join(singular(w) for w in re.findall(r'[a-z]+', str(name).casefold()))), None) or known(' '.join(last)) or known(like) or known(name) or next(iter(difflib.get_close_matches(str(like).casefold(), LOOKS, 1, .82)), None) or fallback
    hue = color(tint, LOOKS[figure][0])
    if len(re.findall(rf'\b{hue}\b', LOOKS[figure][1])) > 1:
        hue = LOOKS[figure][0]              # its spots would vanish in that colour
    return figure, hue
