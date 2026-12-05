import plistlib
import subprocess
import uuid
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/dizail1324-dev/serp-rasp/main"
ROOT = Path(__file__).resolve().parent
UNSIGNED = ROOT / "unsigned.plist"
SIGNED = ROOT / "Расписание.shortcut"


def uid():
    return str(uuid.uuid4()).upper()


def ref(action_id, name):
    return {"OutputUUID": action_id, "OutputName": name, "Type": "ActionOutput"}


def text(value, attachments=None):
    payload = {"string": value}
    if attachments:
        payload["attachmentsByRange"] = attachments
    return {"Value": payload, "WFSerializationType": "WFTextTokenString"}


def attachment(action_id, name):
    return {"Value": ref(action_id, name), "WFSerializationType": "WFTextTokenAttachment"}


def build():
    meta_id = uid()
    keys_id = uid()
    choose_id = uid()
    download_id = uid()
    prefix = f"{BASE_URL}/groups/"
    url = text(
        f"{prefix}\ufffc.txt",
        {f"{{{len(prefix)}, 1}}": ref(choose_id, "Chosen Item")},
    )

    actions = [
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
            "WFWorkflowActionParameters": {
                "UUID": meta_id,
                "WFURL": f"{BASE_URL}/schedule.json",
                "WFHTTPMethod": "GET",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.getvalueforkey",
            "WFWorkflowActionParameters": {
                "UUID": keys_id,
                "WFInput": attachment(meta_id, "Contents of URL"),
                "WFDictionaryKey": "groups",
                "WFGetDictionaryValueType": "Value",
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.choosefromlist",
            "WFWorkflowActionParameters": {
                "UUID": choose_id,
                "WFInput": attachment(keys_id, "Dictionary Value"),
                "WFChooseFromListActionPrompt": "Выбери группу",
                "WFChooseFromListActionSelectMultiple": False,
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
        "WFWorkflowClientVersion": "2607.0.2",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 4282601983,
            "WFWorkflowIconGlyphNumber": 59511,
        },
        "WFWorkflowImportQuestions": [],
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
