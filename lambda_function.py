import json, uuid, boto3
from solver import solve

table = boto3.resource("dynamodb").Table("SeatingEvents")
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST,OPTIONS",
    "Access-Control-Allow-Headers": "content-type",
}

def respond(code, obj):
    return {"statusCode": code, "headers": {"Content-Type": "application/json", **CORS}, "body": json.dumps(obj)}

def lambda_handler(event, context):
    if event.get("requestContext", {}).get("http", {}).get("method") == "OPTIONS":
        return respond(200, {})

    route = event["rawPath"]
    body = json.loads(event.get("body") or "{}")

    if route.endswith("/solve"):
        plan, score = solve(body["tables"], body["groups"], body["conflicts"])
        event_id = str(uuid.uuid4())[:8]
        data = {**body, "plan": plan}
        table.put_item(Item={"eventId": event_id, "data": json.dumps(data)})
        return respond(200, {"eventId": event_id, "plan": plan, "score": score})

    if route.endswith("/late-rsvp"):
        item = table.get_item(Key={"eventId": body["eventId"]})["Item"]
        data = json.loads(item["data"])
        old = data["plan"]
        data["groups"].append(body["group"])
        plan, score = solve(data["tables"], data["groups"], data["conflicts"], prev=old, t0=5)
        moved = [g for g in old if plan[g] != old[g]]
        data["plan"] = plan
        table.put_item(Item={"eventId": body["eventId"], "data": json.dumps(data)})
        return respond(200, {"plan": plan, "score": score, "moved": moved,
                             "newGroupTable": plan[body["group"]["id"]]})

    return respond(404, {"error": "not found"})