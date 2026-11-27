"""Starter content for a real DQTECH workspace, used by `manage.py seed_production`.

Everything here is genuine, reusable teaching material — no fake customers, prices,
bookings or people. Review and edit freely in the workspace after seeding; the
command never overwrites records that already exist.
"""

# (title, category, duration, capacity, summary, [(lesson title, body)], [(prompt, a, b, c, correct)])
COURSES = [
    ('Digital literacy essentials', 'Digital Skills', '3 weeks', 40,
     'Get confident with everyday digital tools: organising files, using email and cloud documents, staying safe online '
     'and protecting your Mobile Money and accounts from scams. Ideal for first-year students, staff and anyone returning to study.',
     [('Your device, files and folders',
       'Learn how files, folders and storage work on a laptop and phone, and how to keep your work organised so you can always find it.\n\n'
       'Activity: create a folder for each course or project, name three files clearly (subject, topic, date), and back one up to cloud storage.'),
      ('Email and cloud documents',
       'Write clear, professional emails with a useful subject line. Create, share and comment on cloud documents, and control who can view or edit them.\n\n'
       'Activity: share a document with a classmate as "viewer", then change it to "editor" and back.'),
      ('Strong passwords and two-step verification',
       'Use a long, unique passphrase for every important account, store passwords in a password manager, and turn on two-step verification wherever it is offered.\n\n'
       'Activity: enable two-step verification on your main email account and save the recovery codes somewhere safe.'),
      ('Spotting scams and protecting Mobile Money',
       'Recognise common scams: fake reversals, "wrong transfer" calls, prize messages and phishing links. Your Mobile Money PIN is only ever entered on your own phone in the '
       'official prompt — never share it with anyone, including people who say they work for a network or a WiFi provider.\n\n'
       'Activity: list three warning signs of a scam message and what you would do instead of replying.')],
     [('Who should you share your Mobile Money PIN with?', 'Customer care agents who call you', 'No one — enter it only in the official prompt on your phone', 'Close friends', 'b'),
      ('What makes a password strong?', 'It is long and unique to one account', 'It is your date of birth', 'It is used on every account so you remember it', 'a')]),

    ('Data analysis with Python', 'Digital Skills', '6 weeks', 30,
     'Turn raw data into clear findings. You will load spreadsheets into Python, clean messy values, summarise results and build charts '
     'you can use in reports, dissertations and business decisions. No previous programming experience needed.',
     [('Setting up: Python, notebooks and your first dataset',
       'Install Python or use a free hosted notebook, then open a CSV file with the pandas library and inspect its rows, columns and data types.\n\n'
       'Activity: load a small dataset and report how many rows and columns it has.'),
      ('Cleaning data',
       'Handle missing values, fix inconsistent spelling and categories, convert text to numbers and dates, and remove duplicates. Always keep the raw file unchanged and record each cleaning step.\n\n'
       'Activity: find and fix three data quality problems in the practice dataset.'),
      ('Summaries and grouping',
       'Calculate counts, averages, medians and percentages, and compare groups with group-by summaries and pivot tables.\n\n'
       'Activity: compare an average value across two or more groups and write one sentence explaining the difference.'),
      ('Charts that communicate',
       'Choose the right chart for the question: bars for comparing categories, lines for change over time, histograms for distributions. Label axes and units, and keep it simple.\n\n'
       'Activity: create one bar chart and one line chart with clear titles.'),
      ('From analysis to report',
       'Structure findings as question, method, result and limitation. Share a reproducible notebook so others can check your work.\n\n'
       'Activity: write a one-page summary of your analysis with two charts.')],
     [('Before cleaning a dataset, what should you do with the original file?', 'Delete it to save space', 'Overwrite it with the cleaned version', 'Keep it unchanged and work on a copy', 'c'),
      ('Which chart is usually best for showing change over time?', 'A line chart', 'A pie chart', 'A table of raw values', 'a')]),

    ('AI for everyday productivity', 'AI Academy', '4 weeks', 40,
     'Use AI assistants responsibly to plan, write, summarise and research faster — while checking facts, protecting private '
     'information and following your institution’s rules on academic integrity.',
     [('What AI assistants can and cannot do',
       'Large language models predict likely text. They are strong at drafting, rephrasing and explaining, but they can state wrong facts confidently and may not know recent events.\n\n'
       'Activity: ask an assistant a question you already know the answer to and note anything it gets wrong.'),
      ('Writing clear prompts',
       'Give context, the goal, the audience, the format you want and any constraints. Ask for step-by-step reasoning or several options, then refine.\n\n'
       'Activity: rewrite a one-line prompt into a detailed prompt and compare the two results.'),
      ('Checking and citing',
       'Verify names, numbers, quotations and references against original sources before you rely on them. Never submit AI output as your own work where your institution forbids it.\n\n'
       'Activity: check three facts from an AI answer against reliable sources.'),
      ('Privacy and safe use',
       'Do not paste passwords, personal data, confidential research data or client information into public AI tools. Remove identifying details first or use an approved tool.\n\n'
       'Activity: list the types of information you would never paste into a public AI tool.')],
     [('What should you do before relying on a fact from an AI assistant?', 'Nothing, AI is always right', 'Verify it against a reliable original source', 'Ask the same question again', 'b'),
      ('Which of these is safe to paste into a public AI tool?', 'A classmate’s phone number and ID', 'Your account password', 'A general question with personal details removed', 'c')]),

    ('Drone operations fundamentals', 'Drone Services', '5 days', 12,
     'A practical introduction to flying small drones safely and professionally: pre-flight checks, flight skills, mission planning '
     'for photos and mapping, battery care and the regulations you must follow before any commercial or campus flight.',
     [('Safety and regulations first',
       'Drones in Ghana are regulated by the Ghana Civil Aviation Authority (GCAA). Check the current GCAA requirements for registration and permissions before flying, '
       'keep the drone in visual line of sight, stay clear of airports, people and crowds, and respect privacy.\n\n'
       'Activity: write down the current rules that apply to your planned flight and where you found them.'),
      ('Pre-flight checklist',
       'Inspect propellers, arms and camera; confirm battery and controller charge; check weather and wind; calibrate the compass if prompted; set a safe return-to-home height; and confirm GPS lock before take-off.\n\n'
       'Activity: complete a full pre-flight checklist with an instructor.'),
      ('Core flight skills',
       'Practise take-off, hover, orientation, smooth turns and landing in an open, approved area. Learn what to do on low battery or signal loss.\n\n'
       'Activity: fly a square pattern and land within a marked area.'),
      ('Planning a mapping mission',
       'Define the area, choose altitude and image overlap, plan the flight path and estimate battery use. Understand how overlapping images become maps.\n\n'
       'Activity: plan a mission for a small site and estimate the number of batteries needed.'),
      ('Batteries, maintenance and data handling',
       'Store and charge lithium batteries safely, log every flight, keep firmware updated, and back up and organise captured images.\n\n'
       'Activity: create a flight log entry and a folder structure for a mission’s data.')],
     [('What should you check before any drone flight in Ghana?', 'Current GCAA requirements for your flight', 'Only the battery level', 'Nothing if the flight is short', 'a'),
      ('Where should you keep the drone during flight?', 'Out of sight to get better shots', 'Within your visual line of sight', 'Above crowds for a better view', 'b')]),

    ('Research methods and data management', 'Research Support', '4 weeks', 30,
     'Plan a research project that holds up: clear questions, appropriate methods, sound sampling, ethical consent, and data '
     'that is organised, backed up and ready for analysis. Designed for final-year and postgraduate students.',
     [('From topic to research question',
       'Narrow a broad topic into a specific, answerable question. Decide whether the question needs a quantitative, qualitative or mixed-methods approach.\n\n'
       'Activity: write your research question and one sentence on why it matters.'),
      ('Sampling and instruments',
       'Choose who to study and how many, and design questionnaires or interview guides that are clear, neutral and tested with a small pilot first.\n\n'
       'Activity: draft five survey questions and pilot them with two people.'),
      ('Ethics and consent',
       'Explain the purpose of the study, get informed consent, protect participants’ identities and follow your institution’s ethics approval process.\n\n'
       'Activity: draft a short consent statement for your study.'),
      ('Organising and protecting research data',
       'Use consistent file names, a data dictionary describing each variable, version control and at least two backups. Store personal data securely and only for as long as needed.\n\n'
       'Activity: create a data dictionary for your instrument.')],
     [('What should you do before running a full survey?', 'Pilot it with a small group', 'Send it to everyone immediately', 'Remove all instructions', 'a'),
      ('Why keep a data dictionary?', 'It replaces the need for backups', 'It records what each variable means and how it is coded', 'It is only needed for qualitative data', 'b')]),

    ('Confident on camera', 'Telegenic Training', '2 days', 16,
     'Present clearly on video calls, recorded lectures, livestreams and stage. Practise voice, posture, framing and structure, '
     'and get recorded feedback you can act on.',
     [('Setting up: light, sound and framing',
       'Face a soft light source, use a quiet room and an external microphone if possible, and frame yourself at eye level with a little space above your head.\n\n'
       'Activity: record a 30-second test and adjust light and framing.'),
      ('Voice and pace',
       'Breathe from the diaphragm, slow down, pause after key points and vary your tone to keep attention.\n\n'
       'Activity: record the same paragraph twice — once rushed, once with pauses — and compare.'),
      ('Structure and delivery',
       'Open with why it matters, make three clear points and close with one action. Look at the lens, not the screen, when you want to connect.\n\n'
       'Activity: deliver a two-minute talk using the three-point structure and review the recording.')],
     [('Where should you look to make eye contact on video?', 'At your own image', 'At the camera lens', 'At your notes', 'b'),
      ('Which light setup is usually most flattering?', 'A bright window behind you', 'A soft light source in front of you', 'A single overhead bulb', 'b')]),
]

# (title, topic, description, meeting note)
STUDY_GROUPS = [
    ('Python & data practice circle', 'Programming and data analysis',
     'Work through practice problems together, review each other’s notebooks and prepare for data projects and interviews.',
     'Meeting times are agreed by members in the group.'),
    ('Research methods circle', 'Research design and writing',
     'Peer support for proposals, literature reviews, instruments and dissertation chapters. Share drafts and give constructive feedback.',
     'Meeting times are agreed by members in the group.'),
    ('AI builders circle', 'Artificial intelligence',
     'Share useful prompts and workflows, test new AI tools responsibly and discuss how AI is changing study and work.',
     'Meeting times are agreed by members in the group.'),
    ('Drone pilots community', 'Drone operations',
     'For trained and trainee pilots: safety notes, mission planning tips, regulation updates and practice-session coordination.',
     'Practice sessions are announced in the group.'),
]
