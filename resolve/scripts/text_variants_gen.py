import json
import re
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

TRANSLATIONS_FILE = Path(
    "/Users/jpl/resolve-test/translations.json"
)

# If True, combinations whose AUTO_ timeline already exists
# are skipped rather than causing an error.
SKIP_EXISTING_TIMELINES = True

# Keep False for the first run. Review the generated timelines
# and Deliver queue, then click Render All manually.
START_RENDERING = False

# Set True only when you intentionally want to remove every
# existing render job before adding the new batch.
CLEAR_RENDER_QUEUE = False

# Optional subsets. Leave as None to process everything in JSON.
ONLY_LANGUAGES = None
# Example: ["en", "fr"]

ONLY_VARIANTS = None
# Example: ["default", "challenge"]

NODE_TO_TRANSLATION_KEY = {
    "HOOK": "hook",
    "INSTRUCTIONS": "instructions",
    "TAGLINE": "tagline",
    "CTA": "cta",
}


# ============================================================
# HELPERS
# ============================================================

def fail(message):
    raise RuntimeError(message)


def safe_name(value):
    """
    Makes a value safe for timeline and output filenames.
    """
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", str(value))
    cleaned = cleaned.strip("_")
    return cleaned or "unnamed"


def get_timelines_by_name(project):
    """
    Returns {timeline_name: timeline_object}.
    """
    timelines = {}

    timeline_count = project.GetTimelineCount()

    for timeline_index in range(1, timeline_count + 1):
        timeline = project.GetTimelineByIndex(timeline_index)

        if timeline is not None:
            timelines[str(timeline.GetName())] = timeline

    return timelines


def find_named_text_nodes(timeline):
    """
    Searches all video tracks, clips and Fusion compositions.

    Returns:
        found_nodes: {
            "HOOK": TextPlusTool,
            ...
        }

        duplicate_names: list of duplicated required node names
    """
    found_nodes = {}
    duplicate_names = []

    video_track_count = timeline.GetTrackCount("video")

    for track_index in range(1, video_track_count + 1):
        clips = timeline.GetItemListInTrack(
            "video",
            track_index
        ) or []

        for clip in clips:
            fusion_comp_count = clip.GetFusionCompCount() or 0

            for comp_index in range(1, fusion_comp_count + 1):
                comp = clip.GetFusionCompByIndex(comp_index)

                if comp is None:
                    continue

                tools = comp.GetToolList() or {}

                for tool in tools.values():
                    try:
                        tool_id = str(tool.ID)
                        tool_name = str(tool.Name)
                    except Exception:
                        continue

                    if (
                        tool_id == "TextPlus"
                        and tool_name in NODE_TO_TRANSLATION_KEY
                    ):
                        if tool_name in found_nodes:
                            duplicate_names.append(tool_name)
                        else:
                            found_nodes[tool_name] = tool

    return found_nodes, duplicate_names


def validate_timeline_nodes(timeline):
    """
    Ensures that the timeline contains exactly one of each
    required named Text+ node.
    """
    found_nodes, duplicates = find_named_text_nodes(timeline)

    missing = [
        node_name
        for node_name in NODE_TO_TRANSLATION_KEY
        if node_name not in found_nodes
    ]

    if missing:
        fail(
            "Timeline '"
            + str(timeline.GetName())
            + "' is missing Text+ nodes: "
            + ", ".join(missing)
        )

    if duplicates:
        fail(
            "Timeline '"
            + str(timeline.GetName())
            + "' contains duplicate Text+ node names: "
            + ", ".join(sorted(set(duplicates)))
        )

    return found_nodes


def apply_translation(timeline, translation):
    """
    Applies one language/variant dictionary to a timeline.
    """
    nodes = validate_timeline_nodes(timeline)

    for node_name, translation_key in NODE_TO_TRANSLATION_KEY.items():
        localized_text = translation[translation_key]
        nodes[node_name].StyledText = localized_text

        print(
            "    ",
            node_name,
            "→",
            localized_text
        )


def duplicate_timeline(master_timeline, new_name):
    """
    Duplicates the master timeline.

    Resolve versions expose timeline duplication through the
    Timeline object's DuplicateTimeline method.
    """
    duplicate_method = getattr(
        master_timeline,
        "DuplicateTimeline",
        None
    )

    if not callable(duplicate_method):
        fail(
            "This Resolve build does not expose "
            "Timeline.DuplicateTimeline() in the console."
        )

    duplicated_timeline = duplicate_method(new_name)

    if duplicated_timeline is None or duplicated_timeline is False:
        fail(
            "Resolve could not duplicate the master timeline as: "
            + new_name
        )

    return duplicated_timeline


def queue_render(
    project,
    timeline,
    preset_name,
    output_directory,
    output_filename
):
    """
    Makes the timeline current, loads the render preset,
    applies destination/name and creates one render job.
    """
    if not project.SetCurrentTimeline(timeline):
        fail(
            "Could not set current timeline: "
            + str(timeline.GetName())
        )

    preset_loaded = project.LoadRenderPreset(preset_name)

    if not preset_loaded:
        fail(
            "Could not load render preset: "
            + preset_name
            + ". Create and save this preset on the Deliver page."
        )

    render_settings = {
        "TargetDir": str(output_directory),
        "CustomName": output_filename
    }

    settings_applied = project.SetRenderSettings(render_settings)

    if not settings_applied:
        fail(
            "Could not apply render settings for: "
            + output_filename
        )

    job_id = project.AddRenderJob()

    if job_id is None or job_id is False:
        fail(
            "Could not add render job for: "
            + output_filename
        )

    return job_id


# ============================================================
# LOAD AND VALIDATE JSON
# ============================================================

if not TRANSLATIONS_FILE.exists():
    fail(
        "Translation file not found: "
        + str(TRANSLATIONS_FILE)
    )

try:
    with TRANSLATIONS_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:
        data = json.load(file)
except json.JSONDecodeError as error:
    fail(
        "Invalid JSON at line "
        + str(error.lineno)
        + ", column "
        + str(error.colno)
        + ": "
        + error.msg
    )

if "project" not in data:
    fail("JSON is missing the 'project' section.")

if "variants" not in data:
    fail("JSON is missing the 'variants' section.")

project_config = data["project"]
all_variants = data["variants"]

required_project_settings = [
    "master_timeline",
    "render_preset",
    "output_directory",
    "filename_prefix",
]

for setting in required_project_settings:
    if setting not in project_config:
        fail(
            "JSON project section is missing: "
            + setting
        )

MASTER_TIMELINE_NAME = str(
    project_config["master_timeline"]
)

RENDER_PRESET = str(
    project_config["render_preset"]
)

OUTPUT_DIRECTORY = Path(
    project_config["output_directory"]
).expanduser()

FILENAME_PREFIX = safe_name(
    project_config["filename_prefix"]
)

OUTPUT_DIRECTORY.mkdir(
    parents=True,
    exist_ok=True
)

if not all_variants:
    fail("No variants were found in the JSON file.")


# ============================================================
# BUILD AND VALIDATE COMBINATION LIST
# ============================================================

combinations = []

for variant_name, languages in all_variants.items():
    if (
        ONLY_VARIANTS is not None
        and variant_name not in ONLY_VARIANTS
    ):
        continue

    if not isinstance(languages, dict):
        fail(
            "Variant '"
            + variant_name
            + "' must contain a language dictionary."
        )

    for language, translation in languages.items():
        if (
            ONLY_LANGUAGES is not None
            and language not in ONLY_LANGUAGES
        ):
            continue

        if not isinstance(translation, dict):
            fail(
                "Translation for "
                + variant_name
                + "/"
                + language
                + " must be an object."
            )

        missing_keys = [
            key
            for key in NODE_TO_TRANSLATION_KEY.values()
            if key not in translation
        ]

        if missing_keys:
            fail(
                "Missing keys in "
                + variant_name
                + "/"
                + language
                + ": "
                + ", ".join(missing_keys)
            )

        combinations.append(
            {
                "variant": str(variant_name),
                "language": str(language),
                "translation": translation,
            }
        )

if not combinations:
    fail(
        "No language/variant combinations matched "
        "the current filters."
    )


# ============================================================
# ACCESS RESOLVE
# ============================================================

project_manager = resolve.GetProjectManager()

if project_manager is None:
    fail("Could not access Resolve's Project Manager.")

current_project = project_manager.GetCurrentProject()

if current_project is None:
    fail("No Resolve project is currently open.")

timelines_by_name = get_timelines_by_name(current_project)

if MASTER_TIMELINE_NAME not in timelines_by_name:
    available = ", ".join(
        sorted(timelines_by_name.keys())
    )

    fail(
        "Master timeline not found: "
        + MASTER_TIMELINE_NAME
        + ". Available timelines: "
        + available
    )

master_timeline = timelines_by_name[
    MASTER_TIMELINE_NAME
]

print(
    "Validating master timeline:",
    MASTER_TIMELINE_NAME
)

validate_timeline_nodes(master_timeline)

print("Master timeline is valid.")
print("Combinations to process:", len(combinations))
print("Output directory:", OUTPUT_DIRECTORY)
print("Render preset:", RENDER_PRESET)
print("")


# ============================================================
# OPTIONAL RENDER QUEUE CLEANUP
# ============================================================

if CLEAR_RENDER_QUEUE:
    delete_result = current_project.DeleteAllRenderJobs()

    if not delete_result:
        fail("Resolve could not clear the render queue.")

    print("Existing render queue cleared.")
    print("")


# ============================================================
# CREATE TIMELINES AND QUEUE JOBS
# ============================================================

created_timelines = []
queued_jobs = []
skipped_timelines = []

for index, combination in enumerate(
    combinations,
    start=1
):
    variant = combination["variant"]
    language = combination["language"]
    translation = combination["translation"]

    safe_language = safe_name(language)
    safe_variant = safe_name(variant)

    generated_timeline_name = (
        "AUTO_"
        + safe_language
        + "_"
        + safe_variant
    )

    output_filename = (
        FILENAME_PREFIX
        + "_"
        + safe_language
        + "_"
        + safe_variant
    )

    language_output_directory = (
        OUTPUT_DIRECTORY
        / safe_language
    )

    language_output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    print(
        "["
        + str(index)
        + "/"
        + str(len(combinations))
        + "]",
        language,
        "/",
        variant
    )

    # Refresh timeline lookup because new timelines are created
    # during the loop.
    timelines_by_name = get_timelines_by_name(
        current_project
    )

    if generated_timeline_name in timelines_by_name:
        if SKIP_EXISTING_TIMELINES:
            print(
                "    Skipped existing timeline:",
                generated_timeline_name
            )

            skipped_timelines.append(
                generated_timeline_name
            )

            print("")
            continue

        fail(
            "Timeline already exists: "
            + generated_timeline_name
        )

    localized_timeline = duplicate_timeline(
        master_timeline,
        generated_timeline_name
    )

    print(
        "    Created timeline:",
        generated_timeline_name
    )

    if not current_project.SetCurrentTimeline(
        localized_timeline
    ):
        fail(
            "Could not select generated timeline: "
            + generated_timeline_name
        )

    apply_translation(
        localized_timeline,
        translation
    )

    job_id = queue_render(
        project=current_project,
        timeline=localized_timeline,
        preset_name=RENDER_PRESET,
        output_directory=language_output_directory,
        output_filename=output_filename,
    )

    created_timelines.append(
        generated_timeline_name
    )

    queued_jobs.append(
        {
            "job_id": job_id,
            "timeline": generated_timeline_name,
            "output": str(
                language_output_directory
                / output_filename
            ),
        }
    )

    print(
        "    Queued render:",
        output_filename
    )
    print("")


# ============================================================
# SAVE AND OPTIONALLY RENDER
# ============================================================

save_result = project_manager.SaveProject()

if not save_result:
    print(
        "Warning: Resolve did not confirm that "
        "the project was saved."
    )

print("========================================")
print("Batch preparation complete")
print("========================================")
print("Created timelines:", len(created_timelines))
print("Queued render jobs:", len(queued_jobs))
print("Skipped timelines:", len(skipped_timelines))

if skipped_timelines:
    print("")
    print("Skipped:")

    for timeline_name in skipped_timelines:
        print("  -", timeline_name)

if queued_jobs:
    print("")
    print("Queued outputs:")

    for job in queued_jobs:
        print(
            "  -",
            job["timeline"],
            "→",
            job["output"]
        )

print("")

if START_RENDERING:
    render_started = current_project.StartRendering()

    if not render_started:
        fail(
            "Render jobs were queued, but Resolve "
            "could not start rendering."
        )

    print("Rendering started.")
else:
    print(
        "Rendering was not started."
    )
    print(
        "Review the generated timelines and Deliver queue, "
        "then click Render All."
    )