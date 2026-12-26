from uuid import uuid4

from .models import Practice, Turn
from .storage import Conflict


def new_turn(focus, depth, question):
    return Turn(id=str(uuid4()), focus=focus, depth=depth, question=question, answer="")


class Workflow:
    def __init__(self, store, model):
        self.store = store
        self.model = model

    def create(self, practice_id, materials):
        self.store.create(practice_id, Practice(
            materials=materials, phase="plan", focuses=[], turns=[], review=None,
        ))

    def advance(self, practice_id):
        version, data = self.store.load(practice_id)
        phase = data["phase"]
        materials = data["materials"]
        if phase == "plan":
            data["focuses"] = self.model.plan(materials)
            data["turns"].append(new_turn(0, 0, data["focuses"][0]["question"]))
            data["phase"] = "answer"
        elif phase == "next":
            turn = data["turns"][-1]
            index = turn["focus"]
            followup = None
            if turn["depth"] < 2:
                history = [item for item in data["turns"] if item["focus"] == index]
                followup = self.model.follow(materials, data["focuses"][index], history)
            if followup:
                next_turn = new_turn(index, turn["depth"] + 1, followup["question"])
                next_turn["followup"] = followup
                data["turns"].append(next_turn)
                data["phase"] = "answer"
            elif index + 1 < len(data["focuses"]):
                data["turns"].append(new_turn(index + 1, 0, data["focuses"][index + 1]["question"]))
                data["phase"] = "answer"
            else:
                data["phase"] = "review"
        elif phase == "review":
            answered = [turn for turn in data["turns"] if turn["answer"]]
            focuses = data["focuses"][:answered[-1]["focus"] + 1]
            data["review"] = self.model.review(materials, focuses, answered)
            data["phase"] = "complete"
        else:
            return
        self.store.save(practice_id, version, data)
        if phase == "next" and data["phase"] == "review":
            self.advance(practice_id)

    def submit(self, practice_id, turn_id, answer):
        answer = answer.strip()
        if not answer:
            raise ValueError("请先填写回答。")
        version, data = self.store.load(practice_id)
        if any(turn["id"] == turn_id and turn["answer"] for turn in data["turns"]):
            return
        if data["phase"] != "answer" or data["turns"][-1]["id"] != turn_id:
            raise Conflict()
        data["turns"][-1]["answer"] = answer
        data["phase"] = "next"
        self.store.save(practice_id, version, data)
        self.advance(practice_id)

    def finish(self, practice_id):
        version, data = self.store.load(practice_id)
        if data["phase"] in {"answer", "next"} and any(t["answer"] for t in data["turns"]):
            data["phase"] = "review"
            self.store.save(practice_id, version, data)
            self.advance(practice_id)
