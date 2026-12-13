from dataclasses import dataclass


@dataclass(frozen=True)
class ValidationTrack:
    id: str
    name: str
    description: str
    evaluation_criteria: tuple[str, ...]


@dataclass(frozen=True)
class InnovationDomain:
    id: str
    name: str
    description: str
    validation_questions: tuple[str, ...]


VALIDATION_TRACKS = {
    "innovation-track": ValidationTrack(
        id="innovation-track",
        name="Innovation Track",
        description="For students, researchers and innovators developing technical or practical solutions.",
        evaluation_criteria=(
            "Problem significance",
            "Technical novelty",
            "Existing research and inventions",
            "Technical feasibility",
            "Resource requirements",
            "Prototype potential",
            "Social or environmental impact",
            "Practical implementation",
        ),
    ),
    "startup-track": ValidationTrack(
        id="startup-track",
        name="Startup Track",
        description="For aspiring entrepreneurs and founders exploring commercial opportunities.",
        evaluation_criteria=(
            "Customer problem",
            "Market demand",
            "Target audience",
            "Competitor analysis",
            "Differentiation",
            "Business model",
            "Commercial feasibility",
            "Growth potential",
        ),
    ),
}


INNOVATION_DOMAINS = {
    "agricultural-technology": InnovationDomain(
        "agricultural-technology",
        "Agricultural Technology",
        "Agricultural technologies, irrigation systems, precision agriculture, smart farming, aquaculture, agroforestry, food technology, rainwater harvesting and greenhouses.",
        (
            "What agricultural problem or inefficiency does the solution address?",
            "Which farmers or agricultural users experience this problem?",
            "What environmental, climate or resource constraints matter?",
            "What existing farming methods or products compete with the proposed solution?",
            "How practical and affordable is implementation for the intended users?",
        ),
    ),
    "computational-intelligence": InnovationDomain(
        "computational-intelligence",
        "Computational Intelligence",
        "Artificial intelligence, machine learning, computer vision, computer and IT engineering, blockchain and data science.",
        (
            "What user or technical problem requires computational intelligence?",
            "What data and infrastructure are available or required?",
            "What alternatives, baselines or existing systems currently solve the problem?",
            "How will technical performance and reliability be measured?",
            "What are the privacy, bias and deployment risks?",
        ),
    ),
    "defence-cyber-security": InnovationDomain(
        "defence-cyber-security",
        "Defence and Cyber Security",
        "Defence innovations, cyber security and data privacy.",
        (
            "What defence or cyber-risk problem does the solution address?",
            "Who is the intended operator or user?",
            "What threat models or existing controls are relevant?",
            "What security, reliability and failure requirements apply?",
            "How can the solution be tested without exposing sensitive information?",
        ),
    ),
    "energy": InnovationDomain(
        "energy",
        "Energy",
        "Renewable energy sources, energy-saving devices, equipment and processes.",
        (
            "What energy problem or efficiency gap does the solution address?",
            "What energy source or conversion technology is proposed?",
            "What infrastructure, scale and operating conditions are required?",
            "What efficiency, cost and environmental measures are relevant?",
            "How practical is deployment and maintenance?",
        ),
    ),
    "healthcare-medical-technology": InnovationDomain(
        "healthcare-medical-technology",
        "Healthcare/Medical Technology",
        "Medical devices, medical electronics, telemedicine, health informatics, pharmaceutical technologies and medical science.",
        (
            "Which patient or healthcare problem does the solution address?",
            "Who are the intended users and clinical stakeholders?",
            "What existing treatments, devices or workflows are alternatives?",
            "What evidence, safety and regulatory requirements apply?",
            "How will clinical usefulness and implementation feasibility be tested?",
        ),
    ),
    "industrial-automation": InnovationDomain(
        "industrial-automation",
        "Industrial Automation",
        "Robotics, instrumentation, Industry 4.0, automatic material handling, microprocessors and IoT.",
        (
            "Which industrial process or task is being improved?",
            "What equipment, sensors and control infrastructure are required?",
            "What alternatives or existing automation solutions are available?",
            "What safety, reliability and interoperability constraints apply?",
            "How practical is deployment, maintenance and integration?",
        ),
    ),
    "mobility": InnovationDomain(
        "mobility",
        "Mobility",
        "Automobile engineering, aerospace engineering, eMobility, battery management, converters, charging systems, material handling, drones and safety equipment.",
        (
            "Which mobility problem or operational need does the solution address?",
            "Which vehicle, infrastructure or operator context is relevant?",
            "What alternatives and existing mobility technologies compete with it?",
            "What safety, performance and regulatory requirements apply?",
            "What infrastructure and operating costs affect implementation?",
        ),
    ),
    "safety": InnovationDomain(
        "safety",
        "Safety",
        "Human, industrial, social and agricultural safety innovations.",
        (
            "Which safety risk or hazard does the solution address?",
            "Who is exposed and what is the likely severity?",
            "What controls or safety solutions already exist?",
            "How should prevention, detection or response be measured?",
            "What misuse or unintended consequences could reduce effectiveness?",
        ),
    ),
    "sustainable-civil-infrastructure": InnovationDomain(
        "sustainable-civil-infrastructure",
        "Sustainable Civil Infrastructure",
        "Roadways, structures, bridges, buildings, underground infrastructure, natural-hazard protection, transportation, tunnelling, civil engineering and architecture.",
        (
            "Which infrastructure problem or community need does the solution address?",
            "What site, structural and environmental conditions apply?",
            "What existing infrastructure methods or materials are alternatives?",
            "What durability, safety and regulatory requirements are relevant?",
            "How feasible is construction, maintenance and lifecycle operation?",
        ),
    ),
    "waste-management": InnovationDomain(
        "waste-management",
        "Waste Management",
        "Recycling, waste-to-energy, biodegradable materials, landfill management, environmental engineering and pollution control.",
        (
            "What waste stream or pollution problem does the solution address?",
            "Who generates the waste and who manages it?",
            "What collection, processing and disposal alternatives exist?",
            "What environmental, health and regulatory constraints apply?",
            "How practical and economically viable is operation at scale?",
        ),
    ),
    "open-innovations": InnovationDomain(
        "open-innovations",
        "Open Innovations",
        "Innovative projects that are not included in the other innovation domains.",
        (
            "What practical problem does the solution address?",
            "Who experiences the problem and why is it significant?",
            "What similar solutions or workarounds already exist?",
            "Which resources and technical capabilities are required?",
            "How can implementation be tested with a small prototype or experiment?",
        ),
    ),
}


def get_domain(domain_id: str | None) -> InnovationDomain:
    if domain_id is None:
        return INNOVATION_DOMAINS["open-innovations"]
    try:
        return INNOVATION_DOMAINS[domain_id]
    except KeyError as error:
        raise ValueError("Unknown innovation domain.") from error


def get_track(track_id: str | None) -> ValidationTrack:
    if track_id is None:
        return VALIDATION_TRACKS["startup-track"]
    try:
        return VALIDATION_TRACKS[track_id]
    except KeyError as error:
        raise ValueError("Unknown validation track.") from error
