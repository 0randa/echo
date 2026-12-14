"""Synthetic, post-anonymisation demo entries for local development indices.

All entries are fictional and contain zero personal identifiers or account linkage.
"""

THOUGHTS_BY_THEME: dict[str, list[str]] = {
    "work_stress": [
        "Even after closing my laptop for the evening, my mind keeps rehearsing tomorrow's stand-up and worrying about what slipped through the cracks today.",
        "Someone senior at my workplace questioned my timeline in front of the whole group, and now I second-guess every update before sending it.",
        "My calendar is stacked with back-to-back calls all day, leaving the actual deep work for late at night when I barely have energy left.",
        "Every message notification makes my chest tighten because it feels like another urgent request landed before I finished the last one.",
        "I took over extra responsibilities when a teammate left, and somehow that temporary coverage quietly became my permanent baseline.",
        "It feels impossible to switch off on Sunday afternoon once my brain starts listing everything due on Monday morning.",
    ],
    "burnout": [
        "Tasks that used to take me twenty minutes now feel like pushing a boulder uphill, and two days off over the weekend barely makes a dent anymore.",
        "I used to care deeply about doing thoughtful work, and lately I just feel hollow watching deadlines pass by.",
        "Even small personal errands feel exhausting because all of my focus disappears into getting through the workday.",
        "I catch myself rereading the same paragraph five times in a row without absorbing a single sentence.",
        "People around me keep saying I look productive from the outside while internally I am running completely on fumes.",
        "Taking a break makes me feel guilty instead of rested, so I end up scrolling in limbo without recovering or finishing anything.",
    ],
    "general_anxiety": [
        "Nothing specific went wrong today, yet my shoulders have been tense since morning as if bad news is right around the corner.",
        "Whenever a message says 'can we chat later?' without context, my mind immediately invents five worst-case scenarios.",
        "Lying down at night is when every minor awkward moment from the past week lines up and replays at full volume.",
        "Trying to make a simple decision turns into an hour of comparing every possible outcome until I freeze completely.",
        "My heart starts racing over small schedule changes even when I logically know everything is manageable.",
        "I keep checking things twice—locks, emails, calendar invites—just to quiet the nagging feeling that I missed something important.",
    ],
    "loneliness": [
        "I talk with plenty of people during the day, yet when the evening goes quiet I realise nobody actually knows how my week has felt.",
        "Moving to a new area made everyday routines feel strangely invisible, like living beside a crowd without belonging to it.",
        "Everyone in my circle seems so busy with their own milestones that reaching out just to talk feels like an interruption.",
        "Scrolling through weekend photos makes it look effortless for other people to stay close while my own chats slowly fade out.",
        "Working remotely all week means sometimes Friday evening arrives before I have had an unscripted conversation out loud.",
        "When good news finally happens, not knowing who to text first stings almost more than having a hard day alone.",
    ],
    "relationship_conflict": [
        "We keep having the exact same argument over small household details when both of us are really just tired and stretched thin.",
        "Bringing up something that hurt my feelings turns defensive so quickly that lately I swallow it just to keep the peace.",
        "Silence after a disagreement feels heavier than the disagreement itself, and neither of us knows how to bridge it first.",
        "I want to be supportive when someone close to me vents, yet lately I feel like an emotional sponge with no space left for myself.",
        "Small misunderstandings over text keep spiralling into hours of tension that probably would have lasted two minutes in person.",
        "Trying to guess what the other person needs without either of us saying it plainly leaves both of us feeling unseen.",
    ],
    "self_doubt": [
        "Everyone around me sounds so certain when they speak up, while I feel like one pointed question will expose how much I am figuring out as I go.",
        "Whenever something goes well I chalk it up to luck or timing, and whenever something goes poorly I treat it as proof I am not cut out for this.",
        "I rewrite a three-sentence reply four times because I worry my first instinct sounds uninformed.",
        "Seeing peers move ahead effortlessly makes me wonder whether I missed an obvious handbook everyone else received.",
        "Positive feedback barely registers for five minutes, whereas one small correction echoes in my head for the rest of the week.",
        "Starting a blank draft feels paralysing when the bar in my head is higher than anything I know how to build on a first pass.",
    ],
    "family_tension": [
        "A ten-minute phone call home can undo a whole week of feeling calm and independent in my own life.",
        "Every conversation steers back toward career expectations I never chose for myself, leaving no room to talk honestly.",
        "Setting even a gentle boundary makes me feel selfish because I know their worry comes from caring in their own way.",
        "Visiting feels like stepping straight back into an older version of myself where none of my recent growth counts.",
        "Trying to mediate between relatives who refuse to speak directly to each other leaves me drained in the middle.",
        "Sharing partial updates has become a habit just to avoid unsolicited advice about decisions I have already worked through.",
    ],
    "overwhelm": [
        "There are ten half-finished tabs open in my head at once, so I jump between tasks all afternoon without closing any of them.",
        "When laundry, bills, messages, and deadlines pile up together, even picking which small thing to touch first feels impossible.",
        "One unexpected errand threw off my morning plan and suddenly the entire rest of the week felt behind schedule.",
        "People keep asking straightforward follow-up questions and I procrastinate replying simply because my mental inbox is full.",
        "Every item on my to-do list looks equally urgent on paper, which tricks my brain into treating all of them like emergencies.",
        "By late afternoon the background noise of ordinary errands and notifications makes me want to shut every screen off.",
    ],
}

RESOLUTIONS: dict[str, dict[int, str]] = {
    "work_stress": {
        0: "At 5:30pm I write tomorrow's single first step on a sticky note and close the lid. Giving my brain proof it is written down stopped the late-night mental loop.",
        2: "Blocking one 90-minute 'no-meeting' hold on my own calendar three mornings a week gave me breathing room before reactive tasks took over.",
        4: "Listing every hidden task I had absorbed on one page and asking my lead which two to drop made the workload visible instead of silently mine.",
    },
    "burnout": {
        0: "Shrinking my daily goal to one genuinely finished thing—and treating everything else as bonus—helped me rebuild momentum without crashing.",
        2: "Taking a 20-minute walk outside without headphones or podcasts gave my head actual quiet instead of swapping work screens for phone screens.",
        5: "Deciding in advance that Saturday morning was guilt-free rest meant I actually rested instead of half-working and half-worrying.",
    },
    "general_anxiety": {
        1: "When an ambiguous message spikes my pulse, I write down the most boring explanation alongside the scary one; nine times out of ten it turns out to be the boring one.",
        2: "Keeping a notepad by the bed to park 2am thoughts on paper lets me tell myself 'I'll look at this at 9am with coffee' and fall back asleep.",
        4: "Slowing my exhale so it is twice as long as my inhale for two minutes settles the physical adrenaline before I try to reason with the thought.",
    },
    "loneliness": {
        0: "Sending a low-pressure voice note to an old friend asking about one specific thing in their week opened up way warmer conversations than 'we should catch up'.",
        1: "Showing up at the same neighbourhood cafe and running club at the same hour each week slowly turned familiar faces into real conversations.",
        4: "Scheduling one short midweek walk or call on Wednesdays broke up the long stretch of quiet remote-work days.",
    },
    "relationship_conflict": {
        0: "Agreeing not to debate anything heavy after 9pm when we are both exhausted cut out half of our circular arguments.",
        1: "Starting with 'the story my brain is telling me is...' instead of 'you always...' kept the other person from going straight on defence.",
        4: "Whenever a text thread gets tense past two replies, switching to a five-minute voice call clears up tone almost immediately.",
    },
    "self_doubt": {
        0: "Keeping a private 'done & solved' folder of tricky problems I figured out gives me concrete receipts when my brain claims everything was luck.",
        2: "Sending the draft after one read-through on low-stakes messages taught me nobody was grading every sentence the way I was.",
        5: "Giving myself permission to write an intentionally ugly first draft for fifteen minutes gets me past the blank-page freeze every time.",
    },
    "family_tension": {
        0: "Calling while walking outside with a natural 20-minute endpoint—like arriving at the grocery store—kept check-ins warm without spiralling.",
        2: "Repeating one calm line ('I hear your concern, and I feel good about my plan') instead of over-explaining stopped turning choices into debates.",
        4: "Stepping out of the go-between role by saying 'that's worth telling them directly' lifted weight that was never mine to carry.",
    },
    "overwhelm": {
        0: "Brain-dumping everything onto scratch paper, circling only three items, and hiding the big list in a drawer lets me focus on one thing at a time.",
        1: "Setting a five-minute timer just to clear one tiny corner—two dishes or one reply—breaks the all-or-nothing paralysis.",
        4: "Sorting tasks into 'must happen today' versus 'loud but can wait until Thursday' usually shrinks today's real list down to two items.",
    },
}
