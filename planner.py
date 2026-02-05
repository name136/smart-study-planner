from datetime import timedelta

TASK_TYPE_DEFAULT_MINUTES = {
    "Study": 60,
    "Revise": 45,
    "MCQ": 30,
    "Mind Map": 30,
    "Assignment": 60,
    "Lab Record": 60,
    "General Reading": 30,
    "Library Materials": 30,
}

def generate_plan(inputs):
    subjects = inputs["subjects"]
    topics = [t.strip() for t in inputs["topics"] if t.strip()]
    task_types = list(dict.fromkeys(inputs["task_types"]))

    start_date = inputs["start_date"]
    duration_days = inputs["duration_days"]

    scheduled = []

    # Day pointer
    day_index = 0

    for subject in subjects:
        for topic in topics:

            # Assign all tasks for this topic to the same day
            d = start_date + timedelta(days=day_index)
            day_name = d.strftime("%A")

            for task_type in task_types:
                scheduled.append({
                    "subject": subject,
                    "topic": topic,
                    "task_type": task_type,
                    "date": d,
                    "day_name": day_name,
                    "title": f"{task_type}: {topic}",
                    "est_minutes": TASK_TYPE_DEFAULT_MINUTES.get(task_type, 30),
                })

            # Move to next day
            day_index += 1

            # If we exceed duration, cycle back
            if day_index >= duration_days:
                day_index = 0

    return scheduled