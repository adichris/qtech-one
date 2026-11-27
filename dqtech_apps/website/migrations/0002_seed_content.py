from django.db import migrations

PROGRAMMES = [
    dict(slug='website-design-development', title='Website design & development', category='digital', icon='fa-globe', order=10, featured=True, request_kind='website',
         tagline='Fast, mobile-first websites for businesses, schools, churches and NGOs.',
         summary='We plan, design and build websites that load quickly, read well on phones and are easy for your team to update.\n\nEvery project starts with a short discovery call to agree goals, pages and content, followed by a design preview before any build work begins.',
         outcomes='Custom responsive design\nContent structure and copy guidance\nContact and enquiry forms\nBasic SEO and analytics setup\nHosting, domain and email guidance\nHandover training for your team',
         audience='Small businesses, schools, institutions, churches and NGOs', duration='2–6 weeks', delivery_format='Remote or on-site'),
    dict(slug='web-mobile-apps', title='Web & mobile applications', category='digital', icon='fa-mobile-screen-button', order=20, featured=True, request_kind='web_app',
         tagline='Portals, dashboards and apps that run your operations.',
         summary='From student portals to booking systems and internal dashboards, we design and build secure web applications and mobile-ready experiences tailored to how your organisation works.',
         outcomes='Requirements workshop\nClickable prototype\nSecure, role-based application\nTesting and deployment support\nMaintenance options',
         audience='Organisations with a process to digitise', duration='6–16 weeks', delivery_format='Remote, milestone-based'),
    dict(slug='branding-digital-content', title='Branding & digital content', category='digital', icon='fa-palette', order=30, request_kind='branding',
         tagline='Logos, brand kits and content that look professional everywhere.',
         summary='A consistent identity across your website, social media and print. We create logos, colour and type systems, templates and launch content.',
         outcomes='Logo and brand guide\nSocial media templates\nPresentation and document templates\nLaunch content pack',
         audience='New ventures and organisations refreshing their image', duration='1–3 weeks', delivery_format='Remote'),
    dict(slug='drone-survey-mapping', title='Drone survey & mapping', category='services', icon='fa-map-location-dot', order=40, featured=True, request_kind='drone',
         tagline='Aerial imagery, mapping and inspection for land, construction and agriculture.',
         summary='Licensed drone operations for site surveys, progress monitoring, agricultural assessment and inspection, with processed maps and imagery delivered through your workspace.',
         outcomes='Flight planning and safety assessment\nHigh-resolution imagery and video\nOrthomosaic maps\nDelivery through your DQTECH workspace',
         audience='Construction, agriculture, real estate and research teams', duration='Per project', delivery_format='On-site'),
    dict(slug='drone-pilot-training', title='Drone pilot training', category='training', icon='fa-helicopter', order=50, request_kind='training',
         tagline='Hands-on training from first flight to professional operations.',
         summary='Practical drone training covering safe flight, regulations, mission planning and basic maintenance, delivered in small groups.',
         outcomes='Flight fundamentals and safety\nRegulations overview\nMission planning\nCare and maintenance',
         audience='Beginners, students and professionals', duration='3–5 days', delivery_format='In person'),
    dict(slug='research-support', title='Research support', category='services', icon='fa-flask', order=60, featured=True, request_kind='research',
         tagline='Data analysis, methodology and writing support for researchers.',
         summary='Support for students, academics and organisations at every stage of research: designing instruments, collecting and analysing data, and presenting findings clearly.',
         outcomes='Research design and instruments\nData cleaning and statistical analysis\nVisualisation and reporting\nWriting and editing support',
         audience='Postgraduate students, academics and NGOs', duration='Flexible', delivery_format='Remote or in person'),
    dict(slug='institutional-digital-support', title='Institutional digital support', category='services', icon='fa-building-columns', order=70, request_kind='institution',
         tagline='Digital systems, connectivity and training for institutions.',
         summary='We help schools, offices and institutions choose, set up and adopt digital tools — from WiFi and devices to learning platforms and staff training.',
         outcomes='Needs assessment\nSystem setup and configuration\nStaff training\nOngoing support plans',
         audience='Schools, universities, offices and public institutions', duration='Ongoing', delivery_format='On-site and remote'),
    dict(slug='digital-ai-academy', title='Digital & AI Academy', category='training', icon='fa-graduation-cap', order=80, featured=True, request_kind='training',
         tagline='Practical courses in digital skills, programming and AI.',
         summary='Structured courses with lessons, assessments and verifiable certificates. Learn at your own pace in the workspace, with live sessions in the Proxy Classroom.',
         outcomes='Structured lessons and resources\nAssessments with instant feedback\nVerifiable completion certificates\nLive classroom sessions',
         audience='Students, job seekers and professionals', duration='2–8 weeks per course', delivery_format='Online and in person'),
    dict(slug='telegenic-training', title='Telegenic training', category='training', icon='fa-video', order=90, request_kind='training',
         tagline='Confidence and presence on camera and on stage.',
         summary='Coaching for presenters, lecturers and professionals who appear on video, livestreams or stage — voice, posture, framing and delivery.',
         outcomes='On-camera presence\nVoice and delivery\nRecording setup basics\nRecorded practice and feedback',
         audience='Presenters, lecturers and executives', duration='1–2 days', delivery_format='In person'),
    dict(slug='study-alliance', title='Study Alliance', category='community', icon='fa-users', order=100, request_kind='training',
         tagline='Peer study groups with shared files and moderated discussion.',
         summary='Join or start a study group on a topic you care about. Groups meet regularly and collaborate in a private, moderated space in the workspace.',
         outcomes='Topic-based study groups\nPrivate discussions and shared files\nRegular meeting schedule',
         audience='Students and lifelong learners', duration='Ongoing', delivery_format='Online and in person'),
]


def seed(apps, schema_editor):
    Programme = apps.get_model('website', 'Programme')
    StaffProfile = apps.get_model('website', 'StaffProfile')
    for data in PROGRAMMES:
        Programme.objects.get_or_create(slug=data['slug'], defaults=data)
    person, _ = StaffProfile.objects.get_or_create(slug='addai-christopher', defaults=dict(
        name='Addai Christopher', role_title='Founder & Lead Consultant', order=1, location='Ghana',
        headline='Building practical digital solutions and teaching the skills to run them.',
        bio=('Addai leads Digital Quotient Technologies, overseeing website and software projects, drone services, '
             'research support and the DQTECH Academy.\n\n'
             'Addai works directly with clients from first conversation to launch, with one goal: every project should '
             'leave the people involved more digitally capable than before.'),
        expertise='Web development, Software engineering, Drone operations, Research support, Digital training, Project management',
        email='adichriz@gmail.com', show_email=True, accepts_requests=True, published=True))
    person.programmes.set(Programme.objects.filter(slug__in=[p['slug'] for p in PROGRAMMES]))


def unseed(apps, schema_editor):
    apps.get_model('website', 'StaffProfile').objects.filter(slug='addai-christopher').delete()
    apps.get_model('website', 'Programme').objects.filter(slug__in=[p['slug'] for p in PROGRAMMES]).delete()


class Migration(migrations.Migration):
    dependencies = [('website', '0001_initial')]
    operations = [migrations.RunPython(seed, unseed)]
