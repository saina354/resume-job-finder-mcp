"""Skill vocabulary and helpers shared by resume analysis and job parsing."""
import re

# canonical name -> extra spellings
TECH = {
    "Python": [], "Java": [], "JavaScript": ["js", "es6"], "TypeScript": [], "C++": [], "C#": [],
    "C": ["c programming", "c language"], "PHP": [], "Ruby": [], "Go": ["golang"], "Rust": [], "Kotlin": [], "Swift": [],
    "Dart": [], "HTML": ["html5"], "CSS": ["css3"], "Sass": ["scss"], "Tailwind CSS": ["tailwind", "tailwindcss"],
    "Bootstrap": [], "React": ["react.js", "reactjs"], "React Native": [], "Next.js": ["nextjs"], "Vue.js": ["vue", "vuejs"],
    "Angular": ["angularjs"], "Redux": [], "Node.js": ["nodejs", "node js"], "Express": ["express.js", "expressjs"],
    "NestJS": ["nest.js"], "Django": [], "Flask": [], "FastAPI": [], "Spring Boot": ["springboot"], "Laravel": [],
    ".NET": ["dotnet", "asp.net"], "Flutter": [], "Android": [], "iOS": [], "REST APIs": ["rest api", "restful"],
    "GraphQL": [], "MongoDB": [], "MySQL": [], "PostgreSQL": ["postgres"], "SQL": [], "Redis": [], "Firebase": [],
    "AWS": ["amazon web services"], "Azure": [], "Google Cloud": ["gcp"], "Docker": [], "Kubernetes": ["k8s"],
    "CI/CD": ["cicd"], "Git": [], "GitHub": [], "Linux": [], "Jest": [], "Selenium": [], "Figma": [],
    "Machine Learning": [], "Deep Learning": [], "Data Analysis": ["data analytics"], "Pandas": [], "NumPy": [],
    "TensorFlow": [], "PyTorch": [], "Power BI": ["powerbi"], "Tableau": [], "Excel": ["ms excel", "microsoft excel"],
    "WordPress": [], "SEO": [], "Manual Testing": [], "Automation Testing": [], "DevOps": [],
}
SOFT = {
    "Communication": [], "Teamwork": ["team work"], "Leadership": [], "Problem Solving": ["problem-solving"],
    "Time Management": [], "Project Management": [], "Customer Service": [], "Sales": [], "Digital Marketing": [],
    "Content Writing": [], "Accounting": [], "Tally": [], "Data Entry": [], "Recruitment": [],
}


def _pattern(name: str, aliases: list[str]) -> re.Pattern:
    words = aliases if name in ("C", "Go") else [name, *aliases]
    if name == "Go":
        words = [*aliases, "Go language", "Go developer"]
    alt = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<![A-Za-z0-9_+#])(?:{alt})(?![A-Za-z0-9_+#])", re.I)


_PATTERNS = {n: _pattern(n, a) for n, a in {**TECH, **SOFT}.items()}


def find_skills(text: str) -> list[str]:
    found = []
    for name, pattern in _PATTERNS.items():
        haystack = text
        if name == "React":
            haystack = re.sub(r"react[\s-]+native", " ", text, flags=re.I)
        if pattern.search(haystack):
            found.append(name)
    return found


def canonical_skill(skill: str) -> str:
    hits = find_skills(skill)
    return hits[0] if len(hits) == 1 else skill.strip()


ROLE_RULES = {
    "Frontend Developer": {"React", "Next.js", "Vue.js", "Angular", "JavaScript", "TypeScript", "HTML", "CSS"},
    "React Developer": {"React", "Next.js", "Redux"},
    "Backend Developer": {"Node.js", "Express", "Django", "FastAPI", "Flask", "Spring Boot", "Laravel", ".NET"},
    "Full Stack Developer": {"React", "Next.js", "Node.js", "Express", "MongoDB", "Django", "Laravel"},
    "Mobile App Developer": {"React Native", "Flutter", "Android", "iOS", "Kotlin", "Swift"},
    "Python Developer": {"Python", "Django", "Flask", "FastAPI"},
    "Data Analyst": {"Data Analysis", "Excel", "SQL", "Power BI", "Tableau", "Pandas"},
    "Machine Learning Engineer": {"Machine Learning", "Deep Learning", "TensorFlow", "PyTorch"},
    "DevOps Engineer": {"DevOps", "Docker", "Kubernetes", "AWS", "CI/CD", "Linux"},
    "QA Engineer": {"Selenium", "Manual Testing", "Automation Testing", "Jest"},
    "Digital Marketing Executive": {"Digital Marketing", "SEO", "Content Writing"},
    "Accountant": {"Accounting", "Tally"},
}

EDUCATION_LEVELS = [
    (4, r"\b(ph\.?d|doctorate)\b"),
    (3, r"\b(m\.?tech|mca|m\.?sc|mba|master'?s?|m\.?com)\b"),
    (2, r"\b(b\.?tech|b\.?e\.|bca|b\.?sc|bachelor'?s?|b\.?com|bba|graduat(?:e|ion)|b\.a\.)"),
    (1, r"\b(diploma|polytechnic)\b"),
]


def education_level(text: str) -> int:
    return next((lvl for lvl, pat in EDUCATION_LEVELS if re.search(pat, text, re.I)), 0)
