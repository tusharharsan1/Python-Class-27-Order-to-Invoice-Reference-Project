PERSON = {"email": "neha@example.com", "password": "password123"}


async def test_a_signup_sends_one_event_with_the_user_id_as_the_key(client, kafka):
    user = (await client.post("/api/v1/auth/signup", json=PERSON)).json()

    [(topic, key, event)] = kafka.sent
    assert topic == "user.registered" and key == str(user["id"])
    assert event["user_id"] == user["id"] and event["email"] == "neha@example.com"


async def test_the_event_has_only_what_readers_need(client, kafka):
    await client.post("/api/v1/auth/signup", json=PERSON)

    assert set(kafka.sent[0][2]) == {"event_id", "occurred_at", "user_id", "email"}  # and never the password hash


async def test_an_email_that_is_taken_sends_no_second_event(client, kafka):
    await client.post("/api/v1/auth/signup", json=PERSON)
    again = await client.post("/api/v1/auth/signup", json=PERSON)

    assert again.status_code == 409 and len(kafka.sent) == 1
