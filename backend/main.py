import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field

from backend.profiling import ProfileError, profile_csv
from backend.property_advisor import CustomerProfile, get_form_options, recommend_areas


def _load_local_env() -> None:
    """Load backend/.env for local dev without overriding real environment values."""
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env()

app = FastAPI(title="Omnivibe API")
ENQUIRY_RECIPIENT = "akshayush007@gmail.com"


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/message")
def message() -> dict[str, str]:
    return {"message": "Welcome to Omnivibe."}


class ContactRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100, pattern=r"^[^\r\n]+$")
    email: EmailStr
    message: str = Field(min_length=10, max_length=2_000)
    projectType: str | None = Field(default=None, max_length=80, pattern=r"^[^\r\n]*$")
    timeline: str | None = Field(default=None, max_length=80, pattern=r"^[^\r\n]*$")
    budget: str | None = Field(default=None, max_length=80, pattern=r"^[^\r\n]*$")
    stack: str | None = Field(default=None, max_length=300)


def build_enquiry_body(request: ContactRequest) -> str:
    """Render one enquiry as plain text, including any qualifying answers."""
    lines = [
        "New Omnivibe enquiry",
        "",
        f"Name: {request.name}",
        f"Email: {request.email}",
    ]

    qualifiers = (
        ("Project type", request.projectType),
        ("Timeline", request.timeline),
        ("Budget", request.budget),
        ("Current stack", request.stack),
    )
    for label, value in qualifiers:
        if value and value.strip():
            lines.append(f"{label}: {value.strip()}")

    lines.extend(["", "Message:", request.message, ""])
    return "\n".join(lines)


def send_enquiry_email(request: ContactRequest) -> None:
    """Deliver one validated enquiry using SMTP credentials from the environment."""
    host = os.environ.get("SMTP_HOST")
    username = os.environ.get("SMTP_USERNAME")
    password = os.environ.get("SMTP_PASSWORD")
    sender = os.environ.get("SMTP_FROM", username or "")
    if not all((host, username, password, sender)):
        raise HTTPException(
            status_code=503,
            detail="Enquiry email service is unavailable. Please try again later.",
        )

    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
    except ValueError as error:
        raise HTTPException(status_code=503, detail="Enquiry email service is unavailable. Please try again later.") from error

    email = EmailMessage()
    email["Subject"] = f"OMNIVIBE ENQUIRY — {request.name.strip()}"
    email["From"] = sender
    email["To"] = ENQUIRY_RECIPIENT
    email["Reply-To"] = str(request.email)
    email.set_content(build_enquiry_body(request))

    try:
        if os.environ.get("SMTP_USE_SSL", "").lower() in {"1", "true", "yes"}:
            with smtplib.SMTP_SSL(host, port, timeout=15) as client:
                client.login(username, password)
                client.send_message(email)
        else:
            with smtplib.SMTP(host, port, timeout=15) as client:
                client.starttls()
                client.login(username, password)
                client.send_message(email)
    except (OSError, smtplib.SMTPException) as error:
        raise HTTPException(
            status_code=502,
            detail="We could not send your enquiry. Please try again later.",
        ) from error


@app.post("/api/contact", status_code=202)
def contact(request: ContactRequest) -> dict[str, str]:
    send_enquiry_email(request)
    return {"message": "Thanks — your enquiry has been sent."}


@app.post("/api/demo/profile")
async def profile_dataset(request: Request) -> dict[str, object]:
    """Profile a small CSV posted as a raw body. Data is parsed in memory and discarded."""
    raw = await request.body()
    filename = request.headers.get("x-filename", "dataset.csv")[:120]
    try:
        return profile_csv(raw, filename=filename)
    except ProfileError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


class PropertyAdvisorRequest(BaseModel):
    customer_name: str = Field(default="Customer", min_length=1, max_length=80)
    intent: str = Field(default="buy", pattern=r"^(buy|sell|both)$")
    life_stage: str = Field(default="relocating", max_length=40)
    budget_min: int | None = Field(default=None, ge=0, le=10_000_000)
    budget_max: int | None = Field(default=None, ge=0, le=10_000_000)
    bedrooms_min: int | None = Field(default=None, ge=0, le=10)
    bedrooms_max: int | None = Field(default=None, ge=0, le=10)
    property_types: list[str] = Field(default_factory=list, max_length=8)
    preferred_regions: list[str] = Field(default_factory=list, max_length=12)
    preferred_cities: list[str] = Field(default_factory=list, max_length=12)
    priorities: list[str] = Field(default_factory=list, max_length=8)
    max_station_walk_minutes: int | None = Field(default=None, ge=1, le=180)
    max_london_commute_minutes: int | None = Field(default=None, ge=1, le=300)
    garden_required: bool = False
    parking_required: bool = False
    household_size: int | None = Field(default=None, ge=1, le=12)
    annual_income: int | None = Field(default=None, ge=0, le=2_000_000)
    risk_tolerance: str = Field(default="medium", pattern=r"^(low|medium|high)$")
    timeline: str = Field(default="exploring", pattern=r"^(asap|3_months|6_months|12_months|exploring)$")
    current_town: str | None = Field(default=None, max_length=80)
    current_property_type: str | None = Field(default=None, max_length=40)
    current_bedrooms: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = Field(default=None, max_length=500)
    limit: int = Field(default=5, ge=1, le=8)
    use_llm: bool = True


@app.get("/api/demo/property-advisor/options")
def property_advisor_options() -> dict[str, object]:
    """Return towns, regions, and bounds for the UK property advisor demo form."""
    try:
        return get_form_options()
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/api/demo/property-advisor/recommend")
def property_advisor_recommend(request: PropertyAdvisorRequest) -> dict[str, object]:
    """Personalised UK area suggestions for a customer brief, scored from the sample book."""
    if request.budget_min is not None and request.budget_max is not None:
        if request.budget_min > request.budget_max:
            raise HTTPException(status_code=422, detail="budget_min cannot exceed budget_max.")
    if request.bedrooms_min is not None and request.bedrooms_max is not None:
        if request.bedrooms_min > request.bedrooms_max:
            raise HTTPException(status_code=422, detail="bedrooms_min cannot exceed bedrooms_max.")

    profile = CustomerProfile(
        customer_name=request.customer_name,
        intent=request.intent,  # type: ignore[arg-type]
        life_stage=request.life_stage,
        budget_min=request.budget_min,
        budget_max=request.budget_max,
        bedrooms_min=request.bedrooms_min,
        bedrooms_max=request.bedrooms_max,
        property_types=request.property_types,
        preferred_regions=request.preferred_regions,
        preferred_cities=request.preferred_cities,
        priorities=request.priorities,
        max_station_walk_minutes=request.max_station_walk_minutes,
        max_london_commute_minutes=request.max_london_commute_minutes,
        garden_required=request.garden_required,
        parking_required=request.parking_required,
        household_size=request.household_size,
        annual_income=request.annual_income,
        risk_tolerance=request.risk_tolerance,  # type: ignore[arg-type]
        timeline=request.timeline,  # type: ignore[arg-type]
        current_town=request.current_town,
        current_property_type=request.current_property_type,
        current_bedrooms=request.current_bedrooms,
        notes=request.notes,
    )
    try:
        return recommend_areas(profile, limit=request.limit, use_llm=request.use_llm)
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if frontend_dist.exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{path_name:path}")
    def spa_fallback(path_name: str) -> FileResponse:
        _ = path_name
        return FileResponse(frontend_dist / "index.html")
