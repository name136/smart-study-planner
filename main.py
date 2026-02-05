import streamlit as st
from datetime import date, datetime, timedelta
import database
from database import init_db, create_goal, add_tasks_to_goal, Goal, Task
from planner import generate_plan
from collections import defaultdict
import pandas as pd

st.set_page_config(page_title="Smart Study Planner", layout="wide")

db = init_db()

st.title("📘 Smart Study Planner")

# =========================================================
# MAIN TABS
# =========================================================
tab_tasks, tab_plan, tab_analytics = st.tabs(["Tasks", "Plan Overview", "Analytics"])

# =========================================================
# TAB 1: TASKS
# =========================================================
with tab_tasks:

    # Always load goals fresh inside the tab
    goals = db.query(Goal).all()
    goal_names = {g.name: g.id for g in goals}

    st.subheader("Plan and Work on Tasks")

    # -------------------------
    # Mode: create / add
    # -------------------------
    mode = st.radio("Choose mode:", ["Create new goal", "Add tasks to existing goal"])

    selected_goal = None
    if mode == "Add tasks to existing goal":
        if goals:
            selected_goal_name = st.selectbox("Select a goal", list(goal_names.keys()))
            selected_goal = db.query(Goal).get(goal_names[selected_goal_name])
        else:
            st.warning("No goals yet. Create a new goal first.")
            mode = "Create new goal"

    # -------------------------
    # Subject tabs
    # -------------------------
    tab_core, tab_ext, tab_custom = st.tabs(
        ["Core Subjects", "Extended Subjects", "Custom Subjects"]
    )

    core_subjects = [
        "Language 1", "Language 2", "Language 3",
        "Mathematics", "Science", "Social Studies", "Computer Science",
    ]

    extended_subjects = [
        "NPTEL", "Coursera", "Online Certification",
        "Self Preparation", "Skill Training",
        "Music", "Dance", "Arts", "Sports",
    ]

    with tab_core:
        core_selected = st.multiselect("Select core subjects", core_subjects)

    with tab_ext:
        extended_selected = st.multiselect("Select extended subjects", extended_subjects)

    with tab_custom:
        if selected_goal:
            custom_list = selected_goal.get_custom_subjects()
        else:
            custom_list = st.session_state.get("temp_custom_subjects", [])

        new_subject = st.text_input("Add custom subject")
        if st.button("Add custom subject"):
            if new_subject and new_subject not in custom_list:
                custom_list.append(new_subject)
                if selected_goal:
                    selected_goal.set_custom_subjects(custom_list)
                    db.commit()
                else:
                    st.session_state["temp_custom_subjects"] = custom_list
                st.success(f"Added: {new_subject}")

        custom_selected = st.multiselect("Select custom subjects", custom_list)

    subjects = core_selected + extended_selected + custom_selected

    # -------------------------
    # Topics and task types
    # -------------------------
    topics_text = st.text_area("Enter topics (one per line)")

    # ⭐ Corrected topic parsing
    topics = [t.strip() for t in topics_text.split("\n") if t.strip()]

    task_types = st.multiselect(
        "Select task types",
        ["Study", "Revise", "MCQ", "Mind Map", "Assignment"],
    )

    start_date = st.date_input("Start date", date.today())
    duration_days = st.number_input("Duration (days)", min_value=1, value=5)

    # ⭐ Goal name moved OUTSIDE button block
    goal_name = st.text_input("Goal name", value=f"Goal {len(goals)+1}")

    # -------------------------
    # Generate plan
    # -------------------------
    if st.button("Generate Plan"):
        if not subjects:
            st.error("Please select at least one subject.")
        elif not topics:
            st.error("Please enter at least one topic.")
        elif not task_types:
            st.error("Please select at least one task type.")
        else:
            inputs = {
                "subjects": subjects,
                "topics": topics,
                "task_types": task_types,
                "start_date": start_date,
                "duration_days": duration_days,
            }
            tasks = generate_plan(inputs)

            if mode == "Create new goal":
                if not goal_name:
                    goal_name = f"Goal {len(goals)+1}"

                # ⭐ Correct goal duration
                end_date = start_date + timedelta(days=duration_days - 1)
                goal = create_goal(db, goal_name, start_date, end_date)

                # attach any temp custom subjects
                temp_custom = st.session_state.get("temp_custom_subjects", [])
                if temp_custom:
                    goal.set_custom_subjects(temp_custom)
                    db.commit()
                    st.session_state["temp_custom_subjects"] = []

                add_tasks_to_goal(db, goal.id, tasks)
                st.success(f"New goal '{goal.name}' created and tasks added.")
                st.rerun()

            else:
                add_tasks_to_goal(db, selected_goal.id, tasks)
                st.success("Tasks added to existing goal.")
                st.rerun()

    # -------------------------
    # Today's tasks
    # -------------------------
    st.markdown("---")
    st.subheader("Today's Tasks")

    today = date.today()
    today_name = today.strftime("%A")
    st.markdown(f"**Tasks for today ({today} — {today_name})**")

    # Always reload goals fresh
    goals = db.query(Goal).all()
    goal_names = {g.name: g.id for g in goals}

    work_goal = None
    if goals:
        work_goal_name = st.selectbox(
            "Select goal to work on", list(goal_names.keys()), key="work_goal_select"
        )
        work_goal = db.query(Goal).get(goal_names[work_goal_name])

    if work_goal:
        tasks_today = db.query(Task).filter(
            Task.goal_id == work_goal.id,
            Task.date == today
        ).all()

        if not tasks_today:
            st.info("No tasks scheduled for today for this goal.")
        else:
            total_est = sum(t.est_minutes for t in tasks_today)
            total_act = sum(t.actual_minutes or 0 for t in tasks_today)

            st.write(f"Estimated time today: {total_est} min")
            st.write(f"Actual time today: {total_act} min")

            for t in tasks_today:
                cols = st.columns([4, 2, 2])
                with cols[0]:
                    done = st.checkbox(
                        f"{t.title} ({t.est_minutes} min)",
                        value=(t.status == "completed"),
                        key=f"task_{t.id}",
                    )
                with cols[1]:
                    actual_val = st.number_input(
                        "Actual (min)",
                        min_value=0,
                        value=t.actual_minutes or 0,
                        key=f"actual_{t.id}",
                    )
                with cols[2]:
                    if st.button("Save", key=f"save_{t.id}"):
                        t.actual_minutes = actual_val
                        t.status = "completed" if done else "pending"
                        db.commit()
                        st.rerun()

# =========================================================
# TAB 2: PLAN OVERVIEW
# =========================================================
with tab_plan:
    st.subheader("Full Plan Overview")

    goals = db.query(Goal).all()
    goal_names = {g.name: g.id for g in goals}

    if not goals:
        st.info("No goals yet. Create a goal to see the plan.")
    else:
        plan_goal_name = st.selectbox(
            "Select goal to view plan",
            list(goal_names.keys()),
            key="plan_goal"
        )
        plan_goal = db.query(Goal).get(goal_names[plan_goal_name])

        # ⭐ Delete Goal Button
        if st.button("Delete this goal"):
        # Delete all tasks for this goal
            db.query(Task).filter(Task.goal_id == plan_goal.id).delete()
        # Delete the goal itself
            db.delete(plan_goal)
            db.commit()
            st.success(f"Goal '{plan_goal_name}' has been deleted.")
            st.rerun()

        all_tasks = db.query(Task).filter(Task.goal_id == plan_goal.id).order_by(Task.date).all()

        if not all_tasks:
            st.info("No tasks found for this goal.")
        else:
            # Group tasks by week index
            def week_index(d):
                delta = (d - plan_goal.start_date).days
                return delta // 7 + 1

            week_groups = defaultdict(list)
            for t in all_tasks:
                w = week_index(t.date)
                week_groups[w].append(t)

            # Display week-wise plan
            for w in sorted(week_groups.keys()):
                st.markdown(f"## Week {w}")

                # Group by date inside week
                day_groups = defaultdict(list)
                for t in week_groups[w]:
                    day_groups[t.date].append(t)

                for d in sorted(day_groups.keys()):
                    st.markdown(f"### {d} ({d.strftime('%A')})")
                    for t in day_groups[d]:
                        st.write(f"- **{t.title}** ({t.est_minutes} min)")

# =========================================================
# TAB 3: ANALYTICS
# =========================================================
with tab_analytics:

    goals = db.query(Goal).all()
    goal_names = {g.name: g.id for g in goals}

    st.subheader("Analytics Dashboard")

    if not goals:
        st.info("No goals yet. Create a goal to see analytics.")
    else:
        analytics_goal_name = st.selectbox(
            "Select goal for analytics", list(goal_names.keys()), key="analytics_goal"
        )
        analytics_goal = db.query(Goal).get(goal_names[analytics_goal_name])

        all_tasks = db.query(Task).filter(Task.goal_id == analytics_goal.id).all()

        if not all_tasks:
            st.info("No tasks for this goal yet.")
        else:
            subtab1, subtab2, subtab3, subtab4 = st.tabs(
                ["Goal Progress", "Subject Progress", "Time Analytics", "Productivity"]
            )

            # Common aggregates
            total_tasks = len(all_tasks)
            completed_tasks = sum(1 for t in all_tasks if t.status == "completed")
            remaining_tasks = total_tasks - completed_tasks

            total_est_all = sum(t.est_minutes for t in all_tasks)
            total_act_all = sum(t.actual_minutes or 0 for t in all_tasks)

            # Week index per task (goal-week)
            def week_index(d):
                delta = (d - analytics_goal.start_date).days
                return delta // 7 + 1

            # -------------------------
            # 1. Goal Progress
            # -------------------------
            with subtab1:
                st.markdown("### Goal Progress")

                progress = completed_tasks / total_tasks if total_tasks > 0 else 0
                st.progress(progress)
                st.write(f"Completed: {completed_tasks}/{total_tasks} tasks")
                st.write(f"Remaining: {remaining_tasks} tasks")

                # Week-wise summary
                week_data = defaultdict(lambda: {"est": 0, "act": 0, "tasks": 0})
                for t in all_tasks:
                    w = week_index(t.date)
                    week_data[w]["est"] += t.est_minutes
                    week_data[w]["act"] += t.actual_minutes or 0
                    week_data[w]["tasks"] += 1

                if week_data:
                    df_weeks = pd.DataFrame(
                        [
                            {
                                "Week": w,
                                "Estimated": v["est"],
                                "Actual": v["act"],
                                "Tasks": v["tasks"],
                            }
                            for w, v in sorted(week_data.items())
                        ]
                    )
                    st.markdown("#### Week-wise Time (Estimated vs Actual)")
                    st.bar_chart(df_weeks.set_index("Week")[["Estimated", "Actual"]])

            # -------------------------
            # 2. Subject Progress
            # -------------------------
            with subtab2:
                st.markdown("### Subject Progress")

                subj_data = defaultdict(lambda: {"est": 0, "act": 0, "total": 0, "done": 0})
                for t in all_tasks:
                    sname = t.subject
                    subj_data[sname]["est"] += t.est_minutes
                    subj_data[sname]["act"] += t.actual_minutes or 0
                    subj_data[sname]["total"] += 1
                    if t.status == "completed":
                        subj_data[sname]["done"] += 1

                rows = []
                for sname, v in subj_data.items():
                    pct = (v["done"] / v["total"] * 100) if v["total"] > 0 else 0
                    rows.append({
                        "Subject": sname,
                        "Progress %": pct,
                        "Estimated": v["est"],
                        "Actual": v["act"],
                    })

                df_subj = pd.DataFrame(rows)
                if not df_subj.empty:
                    st.dataframe(df_subj, use_container_width=True)

                    st.markdown("#### Subject-wise Progress")
                    st.bar_chart(df_subj.set_index("Subject")["Progress %"])

                    st.markdown("#### Subject-wise Time (Estimated vs Actual)")
                    st.bar_chart(df_subj.set_index("Subject")[["Estimated", "Actual"]])

            # -------------------------
            # 3. Time Analytics
            # -------------------------
            with subtab3:
                st.markdown("### Time Analytics")

                # Topic-wise estimated time
                topic_time = defaultdict(int)
                for t in all_tasks:
                    topic_time[t.topic] += t.est_minutes

                if topic_time:
                    df_topic = pd.DataFrame(
                        [{"Topic": k, "Estimated": v} for k, v in topic_time.items()]
                    )
                    st.markdown("#### Topic-wise Estimated Time")
                    st.bar_chart(df_topic.set_index("Topic")["Estimated"])

                # Daily estimated vs actual
                day_data = defaultdict(lambda: {"est": 0, "act": 0})
                for t in all_tasks:
                    day_data[t.date]["est"] += t.est_minutes
                    day_data[t.date]["act"] += t.actual_minutes or 0

                df_days = pd.DataFrame(
                    [
                        {"Date": d, "Estimated": v["est"], "Actual": v["act"]}
                        for d, v in sorted(day_data.items())
                    ]
                )
                if not df_days.empty:
                    st.markdown("#### Daily Estimated vs Actual")
                    st.line_chart(df_days.set_index("Date")[["Estimated", "Actual"]])

            # -------------------------
            # 4. Productivity
            # -------------------------
            with subtab4:
                st.markdown("### Productivity")

                productivity = (total_act_all / total_est_all * 100) if total_est_all > 0 else 0
                st.write(f"**Productivity Score:** {productivity:.1f}%")

                # Estimated vs actual over goal-weeks
                week_prod = defaultdict(lambda: {"est": 0, "act": 0})
                for t in all_tasks:
                    w = week_index(t.date)
                    week_prod[w]["est"] += t.est_minutes
                    week_prod[w]["act"] += t.actual_minutes or 0

                df_wp = pd.DataFrame(
                    [
                        {"Week": w, "Estimated": v["est"], "Actual": v["act"]}
                        for w, v in sorted(week_prod.items())
                    ]
                )
                if not df_wp.empty:
                    st.markdown("#### Week-wise Estimated vs Actual")
                    st.line_chart(df_wp.set_index("Week")[["Estimated", "Actual"]])

                # Best / worst day by productivity
                day_eff = []
                for d, v in sorted(day_data.items()):
                    if v["est"] > 0:
                        eff = (v["act"] / v["est"]) * 100
                        day_eff.append((d, eff))

                if day_eff:
                    best_day = max(day_eff, key=lambda x: x[1])
                    worst_day = min(day_eff, key=lambda x: x[1])
                    st.write(f"Best day: {best_day[0]} — {best_day[1]:.1f}%")
                    st.write(f"Worst day: {worst_day[0]} — {worst_day[1]:.1f}%")