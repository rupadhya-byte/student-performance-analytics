"""Reproduce the fictional downloadable fixtures."""
from pathlib import Path
import random

import pandas as pd

folder = Path(__file__).parent
rng = random.Random(37)
rows = []
for period in ("Quiz 1", "Midterm", "Final"):
    for subject in ("Algebra", "Botany", "Poetry", "Geography", "Robotics"):
        for i in range(1, 61):
            rows.append([f"{i:04}", f"Learner {i:02}", "General Studies", "Year 1",
                         "A" if i <= 30 else "B", subject, period,
                         rng.randint(50, 95), 100, rng.randint(65, 100)])
frame = pd.DataFrame(rows, columns=["Student ID", "Name", "Department", "Class", "Section",
                                    "Subject", "Period", "Marks", "Maximum", "Attendance"])
for name in ("clean", "imperfect"):
    if name == "imperfect":
        frame = frame.astype(object)
        frame.loc[0, "Marks"] = 1
        frame.loc[1, "Marks"] = ""
        frame.loc[2, "Marks"] = "absent"
        frame.loc[3, "Attendance"] = 117
        frame.loc[4, "Marks"] = 105
        frame.loc[5, "Attendance"] = ""
        frame.loc[900] = frame.loc[6]
        frame.loc[901] = frame.loc[7]
        frame.loc[901, "Marks"] = 35
    frame.to_csv(folder / f"{name}.csv", index=False)
    frame.to_excel(folder / f"{name}.xlsx", index=False, engine="openpyxl")
    print(name, len(frame), frame["Student ID"].nunique())
