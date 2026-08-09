import { useEffect, useMemo, useState } from "react";

const LIFE_STAGE_LABELS = {
  first_time_buyer: "First-time buyer",
  upsizing_family: "Upsizing family",
  downsizer: "Downsizer",
  investor: "Investor",
  relocating: "Relocating",
};

const PRIORITY_LABELS = {
  schools: "Schools",
  commute: "Commute",
  green_space: "Green space",
  growth: "Price growth",
  affordability: "Affordability",
  low_crime: "Low crime",
  transport: "Transport",
  energy_efficiency: "Energy efficiency",
};

const SAMPLE_CUSTOMERS = [
  {
    id: "priya",
    label: "Priya — upsizing family",
    brief: "Family of four, South East bias, schools + garden",
    payload: {
      customer_name: "Priya Shah",
      intent: "buy",
      life_stage: "upsizing_family",
      budget_min: 280000,
      budget_max: 480000,
      bedrooms_min: 3,
      bedrooms_max: 5,
      household_size: 4,
      garden_required: true,
      parking_required: true,
      priorities: ["schools", "green_space", "low_crime"],
      preferred_regions: ["South East", "East of England"],
      property_types: ["Semi-Detached", "Detached"],
      risk_tolerance: "low",
      timeline: "6_months",
      notes: "Wants a garden and Outstanding/Good school catchment if possible.",
    },
  },
  {
    id: "james",
    label: "James — buy-to-let",
    brief: "Investor chasing growth under £300k",
    payload: {
      customer_name: "James Cole",
      intent: "buy",
      life_stage: "investor",
      budget_max: 300000,
      bedrooms_min: 1,
      bedrooms_max: 3,
      priorities: ["growth", "affordability", "transport"],
      property_types: ["Flat", "Terraced"],
      risk_tolerance: "medium",
      timeline: "3_months",
      notes: "Happy to look nationally for yield and 12-month momentum.",
    },
  },
  {
    id: "helen",
    label: "Helen — selling in Manchester",
    brief: "Downsizer timing a local sale",
    payload: {
      customer_name: "Helen Brooks",
      intent: "sell",
      life_stage: "downsizer",
      current_town: "Manchester",
      current_property_type: "Terraced",
      current_bedrooms: 3,
      preferred_cities: ["Manchester"],
      priorities: ["transport", "low_crime"],
      risk_tolerance: "low",
      timeline: "asap",
      notes: "Needs a clean pricing story for a spring completion.",
    },
  },
];

const EMPTY_FORM = {
  customer_name: "",
  intent: "buy",
  life_stage: "relocating",
  budget_min: "",
  budget_max: "",
  bedrooms_min: "",
  bedrooms_max: "",
  household_size: "",
  annual_income: "",
  property_types: [],
  preferred_regions: [],
  preferred_cities: [],
  priorities: [],
  max_station_walk_minutes: "",
  max_london_commute_minutes: "",
  garden_required: false,
  parking_required: false,
  risk_tolerance: "medium",
  timeline: "exploring",
  current_town: "",
  current_property_type: "",
  current_bedrooms: "",
  notes: "",
};

function money(value) {
  if (value == null || Number.isNaN(Number(value))) return "—";
  return `£${Number(value).toLocaleString("en-GB")}`;
}

function toggleListValue(list, value) {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

function ChipMulti({ label, options, values, onChange, disabled }) {
  if (!options?.length) return null;
  return (
    <fieldset className="pa-fieldset" disabled={disabled}>
      <legend>{label}</legend>
      <div className="pa-chips">
        {options.map((option) => {
          const active = values.includes(option);
          return (
            <button
              key={option}
              type="button"
              className={`pa-chip${active ? " is-active" : ""}`}
              onClick={() => onChange(toggleListValue(values, option))}
            >
              {PRIORITY_LABELS[option] || option}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

function ScoreBar({ label, value }) {
  const width = Math.max(0, Math.min(100, Number(value) || 0));
  return (
    <div className="pa-score-bar">
      <div className="pa-score-bar-label">
        <span>{label}</span>
        <b>{Math.round(width)}</b>
      </div>
      <div className="pa-score-track" aria-hidden="true">
        <span style={{ width: `${width}%` }} />
      </div>
    </div>
  );
}

export default function PropertyAdvisor() {
  const [options, setOptions] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [result, setResult] = useState(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [activeSample, setActiveSample] = useState(null);
  const [selectedIndex, setSelectedIndex] = useState(0);

  useEffect(() => {
    let cancelled = false;
    async function loadOptions() {
      try {
        const response = await fetch("/api/demo/property-advisor/options");
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not load area options.");
        if (!cancelled) setOptions(data);
      } catch (error) {
        if (!cancelled) setStatus(error.message || "Could not load area options.");
      }
    }
    loadOptions();
    return () => {
      cancelled = true;
    };
  }, []);

  const selected = result?.recommendations?.[selectedIndex] || null;

  const intentHint = useMemo(() => {
    if (form.intent === "sell") return "We score areas for sell-side heat: demand, days on market, and asking achievement.";
    if (form.intent === "both") return "Buy fit and sell liquidity are blended for move-up / move-out conversations.";
    return "Areas are ranked for this buyer's budget, household needs, and stated priorities.";
  }, [form.intent]);

  function updateField(key, value) {
    setActiveSample(null);
    setForm((current) => ({ ...current, [key]: value }));
  }

  function applySample(sample) {
    setActiveSample(sample.id);
    setForm({
      ...EMPTY_FORM,
      ...sample.payload,
      budget_min: sample.payload.budget_min ?? "",
      budget_max: sample.payload.budget_max ?? "",
      bedrooms_min: sample.payload.bedrooms_min ?? "",
      bedrooms_max: sample.payload.bedrooms_max ?? "",
      household_size: sample.payload.household_size ?? "",
      annual_income: sample.payload.annual_income ?? "",
      max_station_walk_minutes: sample.payload.max_station_walk_minutes ?? "",
      max_london_commute_minutes: sample.payload.max_london_commute_minutes ?? "",
      current_bedrooms: sample.payload.current_bedrooms ?? "",
      property_types: sample.payload.property_types || [],
      preferred_regions: sample.payload.preferred_regions || [],
      preferred_cities: sample.payload.preferred_cities || [],
      priorities: sample.payload.priorities || [],
    });
    runRecommend(sample.payload);
  }

  function toPayload(source = form) {
    const numberOrNull = (value) => {
      if (value === "" || value == null) return null;
      const parsed = Number(value);
      return Number.isFinite(parsed) ? parsed : null;
    };

    return {
      customer_name: source.customer_name || "Customer",
      intent: source.intent,
      life_stage: source.life_stage,
      budget_min: numberOrNull(source.budget_min),
      budget_max: numberOrNull(source.budget_max),
      bedrooms_min: numberOrNull(source.bedrooms_min),
      bedrooms_max: numberOrNull(source.bedrooms_max),
      household_size: numberOrNull(source.household_size),
      annual_income: numberOrNull(source.annual_income),
      property_types: source.property_types || [],
      preferred_regions: source.preferred_regions || [],
      preferred_cities: source.preferred_cities || [],
      priorities: source.priorities || [],
      max_station_walk_minutes: numberOrNull(source.max_station_walk_minutes),
      max_london_commute_minutes: numberOrNull(source.max_london_commute_minutes),
      garden_required: Boolean(source.garden_required),
      parking_required: Boolean(source.parking_required),
      risk_tolerance: source.risk_tolerance,
      timeline: source.timeline,
      current_town: source.current_town || null,
      current_property_type: source.current_property_type || null,
      current_bedrooms: numberOrNull(source.current_bedrooms),
      notes: source.notes || null,
      limit: 5,
      use_llm: true,
    };
  }

  async function runRecommend(source) {
    setBusy(true);
    setStatus("Scoring UK areas for this customer…");
    setResult(null);
    setSelectedIndex(0);

    try {
      const response = await fetch("/api/demo/property-advisor/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(toPayload(source)),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not build recommendations.");
      setResult(data);
      setStatus("");
    } catch (error) {
      setStatus(error.message || "Could not build recommendations.");
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    setActiveSample(null);
    runRecommend(form);
  }

  return (
    <div className="demo-panel pa-panel">
      <div className="pa-samples">
        {SAMPLE_CUSTOMERS.map((sample) => (
          <button
            key={sample.id}
            type="button"
            className={`demo-sample${activeSample === sample.id ? " is-active" : ""}`}
            onClick={() => applySample(sample)}
            disabled={busy}
          >
            <strong>{sample.label}</strong>
            <span>{sample.brief}</span>
          </button>
        ))}
      </div>

      <form className="pa-form" onSubmit={handleSubmit}>
        <div className="pa-form-grid">
          <label>
            Customer name
            <input
              value={form.customer_name}
              onChange={(event) => updateField("customer_name", event.target.value)}
              placeholder="e.g. Priya Shah"
              required
            />
          </label>
          <label>
            Intent
            <select value={form.intent} onChange={(event) => updateField("intent", event.target.value)}>
              <option value="buy">Buy — where should they look?</option>
              <option value="sell">Sell — where is the market hottest?</option>
              <option value="both">Both — move plan</option>
            </select>
          </label>
          <label>
            Life stage
            <select value={form.life_stage} onChange={(event) => updateField("life_stage", event.target.value)}>
              {Object.entries(LIFE_STAGE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>
          <label>
            Timeline
            <select value={form.timeline} onChange={(event) => updateField("timeline", event.target.value)}>
              <option value="asap">ASAP</option>
              <option value="3_months">~3 months</option>
              <option value="6_months">~6 months</option>
              <option value="12_months">~12 months</option>
              <option value="exploring">Exploring</option>
            </select>
          </label>
          <label>
            Budget min (£)
            <input
              type="number"
              min="0"
              step="5000"
              value={form.budget_min}
              onChange={(event) => updateField("budget_min", event.target.value)}
              placeholder="250000"
            />
          </label>
          <label>
            Budget max (£)
            <input
              type="number"
              min="0"
              step="5000"
              value={form.budget_max}
              onChange={(event) => updateField("budget_max", event.target.value)}
              placeholder="450000"
            />
          </label>
          <label>
            Bedrooms min
            <input
              type="number"
              min="0"
              max="10"
              value={form.bedrooms_min}
              onChange={(event) => updateField("bedrooms_min", event.target.value)}
            />
          </label>
          <label>
            Bedrooms max
            <input
              type="number"
              min="0"
              max="10"
              value={form.bedrooms_max}
              onChange={(event) => updateField("bedrooms_max", event.target.value)}
            />
          </label>
          <label>
            Household size
            <input
              type="number"
              min="1"
              max="12"
              value={form.household_size}
              onChange={(event) => updateField("household_size", event.target.value)}
            />
          </label>
          <label>
            Annual income (£)
            <input
              type="number"
              min="0"
              step="1000"
              value={form.annual_income}
              onChange={(event) => updateField("annual_income", event.target.value)}
              placeholder="Used if budget blank"
            />
          </label>
          <label>
            Max station walk (min)
            <input
              type="number"
              min="1"
              max="180"
              value={form.max_station_walk_minutes}
              onChange={(event) => updateField("max_station_walk_minutes", event.target.value)}
            />
          </label>
          <label>
            Max London commute (min)
            <input
              type="number"
              min="1"
              max="300"
              value={form.max_london_commute_minutes}
              onChange={(event) => updateField("max_london_commute_minutes", event.target.value)}
            />
          </label>
          <label>
            Risk tolerance
            <select value={form.risk_tolerance} onChange={(event) => updateField("risk_tolerance", event.target.value)}>
              <option value="low">Low — avoid flood / heavy planning risk</option>
              <option value="medium">Medium</option>
              <option value="high">High — open to development upside</option>
            </select>
          </label>
          <label>
            Current town (sell)
            <input
              list="pa-towns"
              value={form.current_town}
              onChange={(event) => updateField("current_town", event.target.value)}
              placeholder="e.g. Manchester"
            />
          </label>
          <label>
            Current property type
            <select
              value={form.current_property_type}
              onChange={(event) => updateField("current_property_type", event.target.value)}
            >
              <option value="">Any / unknown</option>
              {(options?.property_types || []).map((type) => (
                <option key={type} value={type}>{type}</option>
              ))}
            </select>
          </label>
          <label>
            Current bedrooms
            <input
              type="number"
              min="0"
              max="10"
              value={form.current_bedrooms}
              onChange={(event) => updateField("current_bedrooms", event.target.value)}
            />
          </label>
        </div>

        <ChipMulti
          label="Priorities for this customer"
          options={options?.priorities || Object.keys(PRIORITY_LABELS)}
          values={form.priorities}
          onChange={(values) => updateField("priorities", values)}
          disabled={busy}
        />
        <ChipMulti
          label="Property types"
          options={options?.property_types || []}
          values={form.property_types}
          onChange={(values) => updateField("property_types", values)}
          disabled={busy}
        />
        <ChipMulti
          label="Preferred regions"
          options={options?.regions || []}
          values={form.preferred_regions}
          onChange={(values) => updateField("preferred_regions", values)}
          disabled={busy}
        />
        <ChipMulti
          label="Preferred towns / cities"
          options={options?.towns || []}
          values={form.preferred_cities}
          onChange={(values) => updateField("preferred_cities", values)}
          disabled={busy}
        />

        <div className="pa-toggles">
          <label className="pa-check">
            <input
              type="checkbox"
              checked={form.garden_required}
              onChange={(event) => updateField("garden_required", event.target.checked)}
            />
            Garden required
          </label>
          <label className="pa-check">
            <input
              type="checkbox"
              checked={form.parking_required}
              onChange={(event) => updateField("parking_required", event.target.checked)}
            />
            Parking required
          </label>
        </div>

        <label className="pa-notes">
          Notes the agent should honour
          <textarea
            rows={3}
            value={form.notes}
            onChange={(event) => updateField("notes", event.target.value)}
            placeholder="School catchment, pets, WFH office, chain pressure…"
          />
        </label>

        <div className="pa-actions">
          <p className="pa-hint">{intentHint}</p>
          <button className="button" type="submit" disabled={busy}>
            {busy ? "Personalising…" : "Generate area brief"}
          </button>
        </div>
      </form>

      {status ? <p className="demo-status">{status}</p> : null}

      {result ? (
        <div className="pa-result">
          <div className="pa-summary">
            <p className="card-kicker">Personalised for {result.customer.name}</p>
            <h4>{result.summary}</h4>
            <ul className="pa-tips">
              {result.advisor_tips.map((tip) => (
                <li key={tip}>{tip}</li>
              ))}
            </ul>
            <p className="pa-meta">
              Scored from {result.meta.dataset_properties.toLocaleString("en-GB")} sample valuations across{" "}
              {result.meta.dataset_areas} UK areas. Demo data — not a formal valuation.
              {result.meta.llm_used
                ? ` Narrative personalised via OpenRouter (${result.meta.llm_model || "LLM"}).`
                : " Rule-based brief (LLM optional when OPENROUTER_API_KEY is set)."}
            </p>
          </div>

          <div className="pa-result-grid">
            <ol className="pa-rank-list">
              {result.recommendations.map((item, index) => (
                <li key={`${item.town_city}-${item.region}`}>
                  <button
                    type="button"
                    className={`pa-rank-item${index === selectedIndex ? " is-active" : ""}`}
                    onClick={() => setSelectedIndex(index)}
                  >
                    <span className="pa-rank-num">{String(index + 1).padStart(2, "0")}</span>
                    <span className="pa-rank-body">
                      <strong>{item.town_city}</strong>
                      <em>{item.region} · {item.recommended_action.replace(/_/g, " ")}</em>
                    </span>
                    <span className="pa-rank-score">{Math.round(item.match_score)}</span>
                  </button>
                </li>
              ))}
            </ol>

            {selected ? (
              <article className="pa-detail">
                <header>
                  <p className="card-kicker">{selected.region}</p>
                  <h4>{selected.headline}</h4>
                  <p className="pa-detail-score">Match score {Math.round(selected.match_score)} / 100</p>
                </header>

                <div className="pa-market-grid">
                  <div><span>Median estimate</span><b>{money(selected.market.median_estimated_value)}</b></div>
                  <div>
                    <span>Typical band</span>
                    <b>{money(selected.market.value_range[0])}–{money(selected.market.value_range[1])}</b>
                  </div>
                  <div><span>12m growth</span><b>{selected.market.growth_12m_pct == null ? "—" : `${selected.market.growth_12m_pct}%`}</b></div>
                  <div><span>Demand</span><b>{selected.market.demand_index ?? "—"}</b></div>
                  <div><span>Days on market</span><b>{selected.market.avg_days_on_market ?? "—"}</b></div>
                  <div><span>School quality</span><b>{selected.market.school_quality_score ?? "—"}</b></div>
                </div>

                <div className="pa-why">
                  <h5>Why this fits {result.customer.name}</h5>
                  <ul>
                    {selected.why_this_customer.map((reason) => (
                      <li key={reason}>{reason}</li>
                    ))}
                  </ul>
                </div>

                <div className="pa-breakdown">
                  {Object.entries(selected.score_breakdown).map(([key, value]) => (
                    <ScoreBar key={key} label={key.replace(/_/g, " ")} value={value} />
                  ))}
                </div>

                {selected.example_homes?.length ? (
                  <div className="pa-homes">
                    <h5>Example homes from the sample book</h5>
                    <ul>
                      {selected.example_homes.map((home) => (
                        <li key={home.property_id}>
                          <strong>{home.property_type || "Home"}</strong>
                          <span>
                            {home.bedrooms ?? "?"} bed · {home.postcode || "n/a"} · {money(home.estimated_value)}
                            {home.epc ? ` · EPC ${home.epc}` : ""}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {selected.sample_postcodes?.length ? (
                  <p className="pa-postcodes">
                    Sample postcodes: {selected.sample_postcodes.join(" · ")}
                  </p>
                ) : null}
              </article>
            ) : null}
          </div>
        </div>
      ) : null}

      <datalist id="pa-towns">
        {(options?.towns || []).map((town) => (
          <option key={town} value={town} />
        ))}
      </datalist>
    </div>
  );
}
