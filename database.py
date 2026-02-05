from sqlalchemy import (
    create_engine, Column, Integer, String, Date, DateTime,
    ForeignKey
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
import json

Base = declarative_base()


class Goal(Base):
    __tablename__ = "goals"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)

    # Custom subjects stored per goal as JSON list
    custom_subjects = Column(String, default="[]")

    tasks = relationship("Task", back_populates="goal", cascade="all, delete-orphan")

    def get_custom_subjects(self):
        try:
            return json.loads(self.custom_subjects)
        except Exception:
            return []

    def set_custom_subjects(self, subjects_list):
        self.custom_subjects = json.dumps(subjects_list)


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    goal_id = Column(Integer, ForeignKey("goals.id"), nullable=False)

    subject = Column(String, nullable=False)
    topic = Column(String, nullable=False)
    task_type = Column(String, nullable=False)

    date = Column(Date, nullable=False)
    day_name = Column(String, nullable=True)

    title = Column(String, nullable=False)
    est_minutes = Column(Integer, nullable=False)

    status = Column(String, default="pending")
    completed_at = Column(DateTime, nullable=True)

    # Actual time spent by user (for analytics)
    actual_minutes = Column(Integer, nullable=True)

    goal = relationship("Goal", back_populates="tasks")


def init_db():
    engine = create_engine("sqlite:///studyplanner.db")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def create_goal(db, name, start_date, end_date):
    goal = Goal(name=name, start_date=start_date, end_date=end_date)
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def add_tasks_to_goal(db, goal_id, tasks):
    for t in tasks:
        task = Task(
            goal_id=goal_id,
            subject=t["subject"],
            topic=t["topic"],
            task_type=t["task_type"],
            date=t["date"],
            day_name=t["day_name"],
            title=t["title"],
            est_minutes=t["est_minutes"],
        )
        db.add(task)
    db.commit()