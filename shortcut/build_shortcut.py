import plistlib
import subprocess
import uuid
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/dizail1324-dev/serp-rasp/main/groups"
ROOT = Path(__file__).resolve().parent
UNSIGNED = ROOT / "unsigned.plist"
SIGNED = ROOT / "Расписание.shortcut"
DEFAULT_GROUP = "1242"


def uid():
    return str(uuid.uuid4()).upper()


def ref(action_id, name):
    return {"OutputUUID": action_id, "OutputName": name, "Type": "ActionOutput"}


def text(value, attachments=None):
    payload = {"string": value}
    if attachments:
        payload["attachmentsByRange"] = attachments
    return {"Value": payload, "WFSerializationType": "WFTextTokenString"}


def build():
    group_id = uid()
    download_id = uid()
    prefix = f"{BASE_URL}/"
    url = text(
        f"{prefix}\ufffc.txt",
        {f"{{{len(prefix)}, 1}}": ref(group_id, "Text")},
    )

    actions = [
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.gettext",
            "WFWorkflowActionParameters": {
                "UUID": group_id,
                "WFTextActionText": DEFAULT_GROUP,
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
            "WFWorkflowActionParameters": {
                "UUID": download_id,
                "WFURL": url,
                "WFHTTPMethod": "GET",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.notification",
            "WFWorkflowActionParameters": {
                "WFNotificationActionTitle": "Расписание",
                "WFNotificationActionBody": text(
                    "\ufffc", {"{0, 1}": ref(download_id, "Contents of URL")}
                ),
                "WFNotificationActionSound": False,
            },
        },
    ]

    return {
        "WFWorkflowActions": actions,
        "WFWorkflowImportQuestions": [
            {
                "ActionIndex": 0,
                "Category": "Parameter",
                "ParameterKey": "WFTextActionText",
                "Text": "Введи номер группы",
                "DefaultValue": DEFAULT_GROUP,
            }
        ],
        "WFWorkflowClientVersion": "2607.0.2",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 4282601983,
            "WFWorkflowIconGlyphNumber": 59511,
        },
        "WFWorkflowTypes": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowHasShortcutInputVariables": False,
    }


def main():
    workflow = build()
    with UNSIGNED.open("wb") as file:
        plistlib.dump(workflow, file, fmt=plistlib.FMT_XML)
    print(UNSIGNED, len(workflow["WFWorkflowActions"]), "actions")

    result = subprocess.run(
        [
            "curl",
            "--fail",
            "--show-error",
            "--silent",
            "--header",
            "Content-Type: application/octet-stream",
            "--header",
            "X-Filename: Raspisanie.shortcut",
            "--data-binary",
            f"@{UNSIGNED}",
            "--output",
            str(SIGNED),
            "https://sign.shortcuty.app/api/v1/sign",
        ]
    )
    if result.returncode:
        raise SystemExit("signing failed")
    print(SIGNED, SIGNED.stat().st_size)


if __name__ == "__main__":
    main()
