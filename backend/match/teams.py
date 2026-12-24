"""Fictional teams and players, so the demo never states anything about a real person."""
TEAMS = [
    {"name": "Chennai Chargers", "players": [
        "Arjun Raman", "Karthik Selvan", "Vivek Iyer", "Sanjay Menon", "Dinesh Kumaran", "Imran Basha",
        "Harish Pillai", "Naveen Raj", "Prakash Mohan", "Ashwin Babu", "Murali Das"]},
    {"name": "Mumbai Mariners", "players": [
        "Rohan Deshmukh", "Aditya Kulkarni", "Farhan Shaikh", "Nikhil Joshi", "Sameer Patil", "Yash Mehta",
        "Kunal Shah", "Omkar Sawant", "Tushar Gaikwad", "Zaid Ansari", "Pranav Naik"]},
]
ROSTER = [p for t in TEAMS for p in t["players"]]


def team_by_name(name):
    return next(t for t in TEAMS if t["name"] == name)
