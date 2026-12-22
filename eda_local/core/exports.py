"""Generate exports only when requested."""
from datetime import datetime
from io import BytesIO
import json

import pandas as pd

from eda_local.core.profile import quality


def excel(dataset):
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        dataset.data.to_excel(writer, index=False, sheet_name="Cleaned Data")
        if dataset.cleaning_history:
            history = [entry.partition(": ")[::2] for entry in dataset.cleaning_history]
            pd.DataFrame(history, columns=["Timestamp", "Operation"]).to_excel(
                writer, index=False, sheet_name="Cleaning History")
        for sheet in writer.sheets.values():
            for row in sheet:
                for cell in row:
                    if cell.data_type == "f":
                        cell.data_type = "s"
    return buffer.getvalue()


def metadata(dataset):
    stats = quality(dataset.data)
    return json.dumps({
        "dataset_name": dataset.name,
        "export_timestamp": datetime.now().isoformat(),
        "original_shape": dataset.metadata["original_shape"],
        "current_shape": dataset.data.shape,
        "cleaning_operations": dataset.cleaning_history,
        "data_quality_metrics": {"completeness": stats["Completeness %"],
                                 "missing_values": stats["Missing cells"],
                                 "duplicate_rows": stats["Duplicate rows"]},
    }, indent=2)
