# Garmin Workout Planner MCP

Local stdio MCP server for turning AI-extracted workout drafts from images or text into Garmin Connect workouts.

The AI client reads a workout image or text plan and sends structured `WorkoutDraft` JSON to this server. The server validates and previews the workout, returns a short-lived `confirmation_id`, and uploads only when `upload_validated_workout` is called with `confirmed=true`.

## Setup

```bash
uv sync
uv run garmin-workout-auth
```

`garmin-workout-auth` prompts for Garmin credentials and MFA once, then stores reusable tokens under `~/.garmin-workout-mcp/tokens` by default. Do not put the Garmin password in MCP client configuration.

## Run

```bash
uv run garmin-workout-mcp
```

Example MCP client command:

```json
{
  "command": "uv",
  "args": ["run", "garmin-workout-mcp"],
  "cwd": "/path/to/garmin-workout-mcp"
}
```

## Tools

- `get_profile_defaults`: reads metric defaults, devices, and HR zones only.
- `validate_workout_draft`: validates structured workout JSON, normalizes units, maps Garmin workout/exercise types, and returns preview/warnings plus `confirmation_id` when uploadable.
- `upload_validated_workout`: uploads a previously validated draft only when `confirmed=true`; confirmation IDs expire after 30 minutes.
- `list_workouts`: read-only helper for existing Garmin workouts.

## Prompt

- `workout_from_image`: extraction instructions for producing supported `WorkoutDraft` JSON from an image or text plan.

## Tests

```bash
uv run pytest
```

Normal tests mock Garmin network behavior. The gated live upload test is disabled unless explicitly enabled:

```bash
GARMIN_LIVE_TEST=1 uv run pytest tests/test_live_integration.py
```
