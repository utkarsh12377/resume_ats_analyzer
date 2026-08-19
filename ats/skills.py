"""Skill taxonomy used to turn raw resume/JD text into normalised, categorised skills.

The taxonomy is intentionally hand-curated rather than learned: an ATS-style
analyser needs *explainable* matches ("you are missing Kubernetes"), and a small
alias table gives far better precision than fuzzy string matching.
"""

from typing import Dict, List, Set

# category -> canonical skill -> aliases (all lowercase, already normalised)
TAXONOMY: Dict[str, Dict[str, List[str]]] = {
    'Languages': {
        'python': ['python3', 'py'],
        'javascript': ['js', 'ecmascript', 'es6'],
        'typescript': ['ts'],
        'java': [],
        'c++': ['cpp', 'c plus plus'],
        'c#': ['csharp', 'c sharp', 'dotnet', '.net'],
        'go': ['golang'],
        'rust': [],
        'ruby': [],
        'php': [],
        'swift': [],
        'kotlin': [],
        'scala': [],
        'sql': [],
        'bash': ['shell', 'shell scripting', 'zsh'],
        'html': ['html5'],
        'css': ['css3', 'scss', 'sass'],
    },
    'Frameworks & Libraries': {
        'react': ['reactjs', 'react.js'],
        'next.js': ['nextjs', 'next js'],
        'angular': ['angularjs'],
        'vue': ['vuejs', 'vue.js'],
        'node.js': ['node', 'nodejs'],
        'express': ['expressjs', 'express.js'],
        'django': [],
        'flask': [],
        'fastapi': ['fast api'],
        'spring boot': ['spring', 'springboot'],
        'rails': ['ruby on rails'],
        'laravel': [],
        'tailwind': ['tailwindcss'],
        'bootstrap': [],
        'jquery': [],
        'graphql': [],
        'rest': ['rest api', 'restful', 'rest apis', 'restful apis'],
        'grpc': [],
        'microservices': ['microservice'],
    },
    'Data & AI': {
        'pandas': [],
        'numpy': [],
        'scikit-learn': ['sklearn', 'scikit learn'],
        'tensorflow': [],
        'pytorch': ['torch'],
        'machine learning': ['ml'],
        'deep learning': [],
        'nlp': ['natural language processing'],
        'computer vision': ['opencv'],
        'llm': ['large language models', 'genai', 'generative ai'],
        'data analysis': ['data analytics'],
        'data engineering': ['etl', 'elt'],
        'spark': ['pyspark', 'apache spark'],
        'hadoop': [],
        'airflow': ['apache airflow'],
        'tableau': [],
        'power bi': ['powerbi'],
    },
    'Cloud & DevOps': {
        'aws': ['amazon web services', 'ec2', 's3', 'lambda'],
        'azure': ['microsoft azure'],
        'gcp': ['google cloud', 'google cloud platform'],
        'docker': ['containerization', 'containerisation', 'containers'],
        'kubernetes': ['k8s'],
        'terraform': [],
        'ansible': [],
        'ci/cd': ['cicd', 'continuous integration', 'continuous delivery', 'continuous deployment'],
        'jenkins': [],
        'github actions': ['gh actions'],
        'linux': ['unix'],
        'nginx': [],
        'serverless': [],
        'monitoring': ['observability', 'prometheus', 'grafana', 'datadog'],
    },
    'Databases': {
        'postgresql': ['postgres', 'psql'],
        'mysql': [],
        'mongodb': ['mongo'],
        'redis': [],
        'elasticsearch': ['elastic search', 'opensearch'],
        'sqlite': [],
        'dynamodb': [],
        'cassandra': [],
        'snowflake': [],
        'nosql': [],
    },
    'Tools & Practices': {
        'git': ['github', 'gitlab', 'version control'],
        'agile': ['scrum', 'kanban'],
        'jira': [],
        'testing': ['unit testing', 'unit tests', 'integration testing', 'pytest', 'jest', 'junit', 'tdd'],
        'code review': ['code reviews'],
        'system design': ['architecture', 'distributed systems'],
        'api design': [],
        'security': ['oauth', 'authentication', 'authorization'],
        'figma': [],
        'jupyter': ['notebooks'],
    },
    'Soft Skills': {
        'communication': ['communicating', 'presentation'],
        'leadership': ['led', 'leading', 'mentoring', 'mentor'],
        'collaboration': ['teamwork', 'cross-functional', 'cross functional'],
        'problem solving': ['problem-solving', 'analytical'],
        'ownership': ['self-starter', 'autonomy'],
        'stakeholder management': ['stakeholders'],
    },
}

# Verbs that signal impact in a resume bullet.
ACTION_VERBS: Set[str] = {
    'achieved', 'architected', 'automated', 'built', 'created', 'decreased', 'delivered',
    'deployed', 'designed', 'developed', 'directed', 'drove', 'enabled', 'engineered',
    'enhanced', 'established', 'expanded', 'generated', 'implemented', 'improved',
    'increased', 'initiated', 'integrated', 'launched', 'led', 'maintained', 'managed',
    'migrated', 'optimized', 'optimised', 'orchestrated', 'owned', 'pioneered', 'reduced',
    'refactored', 'resolved', 'scaled', 'shipped', 'simplified', 'spearheaded', 'streamlined',
    'supported', 'tested', 'trained', 'transformed',
}

# Words that are pure job-ad boilerplate and should never count as keywords.
BOILERPLATE: Set[str] = {
    'a', 'about', 'above', 'across', 'after', 'all', 'also', 'an', 'and', 'any', 'are', 'as',
    'at', 'be', 'been', 'being', 'benefits', 'both', 'but', 'by', 'candidate', 'candidates',
    'company', 'competitive', 'day', 'do', 'each', 'else', 'equal', 'etc', 'excellent',
    'experience', 'experienced', 'familiar', 'for', 'from', 'good', 'great', 'growing',
    'has', 'have', 'having', 'he', 'her', 'here', 'his', 'how', 'ideal', 'if', 'in',
    'including', 'into', 'is', 'it', 'its', 'job', 'join', 'knowledge', 'looking', 'many',
    'may', 'more', 'most', 'must', 'need', 'needs', 'new', 'not', 'of', 'on', 'one', 'only',
    'opportunity', 'or', 'other', 'our', 'out', 'over', 'plus', 'position', 'preferred',
    'proven', 'required', 'requirements', 'responsibilities', 'role', 'seeking', 'seeks',
    'she', 'should', 'skill', 'skills', 'so', 'solid', 'some', 'strong', 'such', 'team',
    'teams', 'than', 'that', 'the', 'their', 'them', 'then', 'there', 'these', 'they',
    'this', 'those', 'through', 'to', 'up', 'us', 'use', 'using', 'very', 'want', 'we',
    'well', 'were', 'what', 'when', 'where', 'which', 'while', 'who', 'will', 'with',
    'within', 'work', 'working', 'would', 'year', 'years', 'you', 'your',
}

# Sections an ATS-friendly resume is expected to contain.
SECTION_PATTERNS = {
    'contact': r'\b(email|phone|linkedin|github|portfolio|mobile)\b',
    'summary': r'\b(summary|profile|objective|about me)\b',
    'skills': r'\b(skills|technical skills|technologies|tech stack|competencies)\b',
    'experience': r'\b(experience|employment|work history|professional experience|internship)\b',
    'education': r'\b(education|academic|degree|university|college|bachelor|master)\b',
    'projects': r'\b(projects|project|portfolio|open source)\b',
    'certifications': r'\b(certification|certifications|certificate|certified|licenses)\b',
}

# Human-readable coaching for the most common missing skills.
SKILL_HINTS: Dict[str, str] = {
    'docker': 'Mention containerised services you shipped — Dockerfiles, image size wins, local dev parity.',
    'kubernetes': 'Add Kubernetes work: deployments, autoscaling, Helm charts, or cluster troubleshooting.',
    'aws': 'Name the exact AWS services you used (EC2, S3, Lambda, RDS) rather than just "cloud".',
    'gcp': 'Call out the GCP services you touched (GKE, BigQuery, Cloud Run).',
    'azure': 'List the Azure services you used (App Service, Functions, AKS).',
    'sql': 'Show SQL depth: schema design, query optimisation, or the size of the data you handled.',
    'postgresql': 'Reference PostgreSQL explicitly — indexes, migrations, or performance tuning.',
    'elasticsearch': 'Describe Elasticsearch usage: index design, query tuning, or cluster scale.',
    'testing': 'Add a line on your testing practice (pytest/jest, coverage %, CI gates).',
    'ci/cd': 'Show a pipeline you own — GitHub Actions, Jenkins, or GitLab CI, plus what it automates.',
    'rest': 'Describe REST APIs you designed: endpoints, versioning, auth, throughput.',
    'graphql': 'Mention GraphQL schema/resolver work and why it beat REST for that case.',
    'react': 'Highlight React work: component architecture, state management, performance.',
    'python': 'Foreground Python projects, the libraries used, and what they produced.',
    'machine learning': 'Add an ML project with the model, dataset size, and the metric you moved.',
    'microservices': 'Explain a service you split out and the boundaries/contracts you chose.',
    'system design': 'Add one architecture decision you made and the trade-off behind it.',
    'leadership': 'Show scope: people mentored, projects led, or decisions you owned.',
    'communication': 'Reference docs, RFCs, or demos you delivered to non-engineers.',
}


# Correct casing for the names that title-casing would mangle (Aws, Ci/Cd, Fastapi).
DISPLAY_NAMES: Dict[str, str] = {
    'aws': 'AWS', 'gcp': 'GCP', 'sql': 'SQL', 'nosql': 'NoSQL', 'ci/cd': 'CI/CD',
    'rest': 'REST', 'grpc': 'gRPC', 'graphql': 'GraphQL', 'api design': 'API design',
    'html': 'HTML', 'css': 'CSS', 'php': 'PHP', 'nlp': 'NLP', 'llm': 'LLM',
    'javascript': 'JavaScript', 'typescript': 'TypeScript', 'fastapi': 'FastAPI',
    'postgresql': 'PostgreSQL', 'mysql': 'MySQL', 'mongodb': 'MongoDB', 'sqlite': 'SQLite',
    'dynamodb': 'DynamoDB', 'elasticsearch': 'Elasticsearch', 'node.js': 'Node.js',
    'next.js': 'Next.js', 'github actions': 'GitHub Actions', 'power bi': 'Power BI',
    'c++': 'C++', 'c#': 'C#', 'scikit-learn': 'scikit-learn', 'pytorch': 'PyTorch',
    'tensorflow': 'TensorFlow', 'numpy': 'NumPy', 'pandas': 'pandas', 'jquery': 'jQuery',
    'jira': 'Jira', 'linux': 'Linux', 'nginx': 'nginx', 'redis': 'Redis',
    'docker': 'Docker', 'kubernetes': 'Kubernetes', 'terraform': 'Terraform',
    'jenkins': 'Jenkins', 'python': 'Python', 'java': 'Java', 'go': 'Go', 'rust': 'Rust',
    'ruby': 'Ruby', 'swift': 'Swift', 'kotlin': 'Kotlin', 'scala': 'Scala', 'bash': 'Bash',
    'react': 'React', 'angular': 'Angular', 'vue': 'Vue', 'django': 'Django', 'flask': 'Flask',
    'express': 'Express', 'spring boot': 'Spring Boot', 'rails': 'Rails', 'laravel': 'Laravel',
    'tailwind': 'Tailwind', 'bootstrap': 'Bootstrap', 'azure': 'Azure', 'ansible': 'Ansible',
    'airflow': 'Airflow', 'spark': 'Spark', 'hadoop': 'Hadoop', 'snowflake': 'Snowflake',
    'cassandra': 'Cassandra', 'tableau': 'Tableau', 'figma': 'Figma', 'jupyter': 'Jupyter',
    'git': 'Git', 'agile': 'Agile', 'serverless': 'Serverless', 'microservices': 'Microservices',
}


def display_name(skill: str) -> str:
    """Human-facing label for a canonical skill."""
    canonical = canonical_skill(skill)
    if canonical in DISPLAY_NAMES:
        return DISPLAY_NAMES[canonical]
    return ' '.join(word.capitalize() for word in canonical.split())


def _build_lookup():
    """Flatten the taxonomy into alias -> canonical and canonical -> category."""
    alias_map = {}
    category_of = {}
    for category, skills in TAXONOMY.items():
        for canonical, aliases in skills.items():
            category_of[canonical] = category
            alias_map[canonical] = canonical
            for alias in aliases:
                alias_map[alias] = canonical
    return alias_map, category_of


ALIAS_MAP, CATEGORY_OF = _build_lookup()

# Longest phrases first so "machine learning" wins over "learning".
ALL_TERMS: List[str] = sorted(ALIAS_MAP.keys(), key=len, reverse=True)


def canonical_skill(term: str) -> str:
    """Map any alias to its canonical skill name (or return the term unchanged)."""
    return ALIAS_MAP.get(term.lower().strip(), term.lower().strip())


def category_for(skill: str) -> str:
    return CATEGORY_OF.get(canonical_skill(skill), 'Other')


def hint_for(skill: str) -> str:
    canonical = canonical_skill(skill)
    return SKILL_HINTS.get(
        canonical,
        'Add a project or bullet that demonstrates {} with a concrete outcome.'
        .format(display_name(canonical)),
    )
