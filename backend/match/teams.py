"""A simulated fixture with fictional players, so the demo never states anything about a real person."""
TEAMS = [
    {"name": "India", "players": [
        "Arjun Raman", "Karthik Selvan", "Vivek Iyer", "Sanjay Menon", "Dinesh Kumaran", "Imran Basha",
        "Harish Pillai", "Naveen Raj", "Prakash Mohan", "Ashwin Babu", "Murali Das"]},
    {"name": "Australia", "players": [
        "Liam Carter", "Noah Bennett", "Ethan Walsh", "Mason Reid", "Lachlan Doyle", "Cooper Hayes",
        "Riley Nash", "Angus Porter", "Flynn Gallagher", "Declan Shaw", "Hamish Boyd"]},
]
ROSTER = [p for t in TEAMS for p in t["players"]]


def team_by_name(name):
    return next(t for t in TEAMS if t["name"] == name)
