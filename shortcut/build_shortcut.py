import plistlib
import subprocess
import uuid
from pathlib import Path

GROUPS = [
    "1242",
    "1461",
    "1462",
    "1361",
    "2261",
    "1661",
    "1451",
    "1452",
    "1351",
    "2251",
    "1441",
    "1442",
    "1341",
    "2141",
    "2041",
    "2131",
]
BASE_URL = "https://raw.githubusercontent.com/dizail1324-dev/serp-rasp/main/groups"
ROOT = Path(__file__).resolve().parent
UNSIGNED = ROOT / "unsigned.plist"
SIGNED = ROOT / "Расписание.shortcut"


def uid():
    return str(uuid.uuid4()).upper()


def menu_action(grouping, mode, title=None):
    parameters = {"GroupingIdentifier": grouping, "WFControlFlowMode": mode}
    if title:
        parameters["WFMenuItemTitle"] = title
    return {
        "WFWorkflowActionIdentifier": "is.workflow.actions.choosefrommenu",
        "WFWorkflowActionParameters": parameters,
    }


def build():
    grouping = uid()
    actions = [
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.choosefrommenu",
            "WFWorkflowActionParameters": {
                "GroupingIdentifier": grouping,
                "WFControlFlowMode": 0,
                "WFMenuItems": GROUPS,
                "WFMenuPrompt": "Выбери группу",
            },
        }
    ]

    for group in GROUPS:
        download_id = uid()
        actions.append(menu_action(grouping, 1, group))
        actions.append(
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
                "WFWorkflowActionParameters": {
                    "UUID": download_id,
                    "WFURL": f"{BASE_URL}/{group}.txt",
                    "WFHTTPMethod": "GET",
                },
            }
        )
        actions.append(
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.notification",
                "WFWorkflowActionParameters": {
                    "WFNotificationActionTitle": f"Расписание {group}",
                    "WFNotificationActionBody": {
                        "Value": {
                            "string": "\ufffc",
                            "attachmentsByRange": {
                                "{0, 1}": {
                                    "OutputName": "Contents of URL",
                                    "OutputUUID": download_id,
                                    "Type": "ActionOutput",
                                }
                            },
                        },
                        "WFSerializationType": "WFTextTokenString",
                    },
                    "WFNotificationActionSound": False,
                },
            }
        )

    actions.append(menu_action(grouping, 2))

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
    with UNSIGNED.open("wb") as file:
        plistlib.dump(build(), file, fmt=plistlib.FMT_XML)
    print(UNSIGNED)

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
    if result.returncode == 0:
        print(SIGNED, SIGNED.stat().st_size)
    else:
        print("signing failed")


if __name__ == "__main__":
    main()
