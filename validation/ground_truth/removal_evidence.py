"""Pinned SATDBailiff workbook and comment normalization."""
DATA_REVISION = "8f2cbc6fef31e3286e0971e821e81d0db9f4da08"
ARTIFACTS = {
    "sample-validation.xlsx": "7ee1038e3413f720bbee0738095ba219b1e3591c777effd97f6bd7b700b21185",
}


def normalized(text):
    return " ".join(text.casefold().split())
