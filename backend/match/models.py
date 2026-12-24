from django.db import models


class User(models.Model):
    email = models.CharField(max_length=254, unique=True)
    name = models.CharField(max_length=40)
    password = models.CharField(max_length=200)
    role = models.CharField(max_length=5, default="fan")  # fan | admin
    created_at = models.DateTimeField(auto_now_add=True)

    is_authenticated = True

    def public(self):
        return {"id": self.id, "email": self.email, "name": self.name, "role": self.role}


class Match(models.Model):
    id = models.CharField(primary_key=True, max_length=20)
    title = models.CharField(max_length=100)
    auto = models.BooleanField()
    last_seq = models.BigIntegerField(default=0)
    cur_innings = models.IntegerField(default=1)
    cur_over = models.IntegerField(default=0)
    state = models.JSONField()


class Ball(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, db_index=False)
    seq = models.BigIntegerField()
    game = models.IntegerField()
    data = models.JSONField()
    commentary = models.TextField(null=True)
    commentary_source = models.CharField(max_length=10, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["match", "seq"], name="ball_seq")]
        indexes = [models.Index(fields=["match", "game", "seq"])]

    def message(self):
        return {**self.data, "type": "ball", "seq": self.seq, "commentary": self.commentary, "commentarySource": self.commentary_source}


class Prediction(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, db_index=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    game = models.IntegerField()
    innings = models.IntegerField()
    over_no = models.IntegerField()
    bucket = models.CharField(max_length=4)
    points = models.IntegerField(null=True)
    actual_runs = models.IntegerField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["match", "user", "game", "innings", "over_no"], name="one_per_over")]


class ChatMessage(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.CharField(max_length=280)
    created_at = models.DateTimeField(auto_now_add=True)


class Summary(models.Model):
    match_id_ref = models.CharField(max_length=20)
    game = models.IntegerField()
    innings = models.IntegerField()
    data = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["match_id_ref", "game", "innings"], name="one_summary")]


class PushSubscription(models.Model):
    endpoint = models.CharField(primary_key=True, max_length=600)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    match_id_ref = models.CharField(max_length=20)
    data = models.JSONField()


class KeyValue(models.Model):
    key = models.CharField(primary_key=True, max_length=40)
    value = models.JSONField()


class Lease(models.Model):
    name = models.CharField(primary_key=True, max_length=20)
    holder = models.CharField(max_length=40)
    expires = models.DateTimeField()
