"""Anonymous chat between a Secret Santa and their giftee (JSON, polled by the page).

role "giftee": I'm the Secret Santa talking to the person I gift. They don't know it's me.
role "santa":  I'm talking to my own Secret Santa, whose name I never see.
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404

from events.models import EventMember

from .models import ChatMessage


def _thread(request, pk, role):
    me = get_object_or_404(EventMember.objects.select_related("event", "giftee"), event_id=pk, user=request.user)
    if not me.event.is_drawn:
        raise Http404
    if role == "giftee":
        if not me.giftee_id or not me.has_revealed:
            raise Http404
        return me, True  # thread owner is me; I write as the santa
    if role == "santa":
        santa = EventMember.objects.filter(giftee=me).first()
        if santa is None:
            raise Http404
        return santa, False  # thread owner is my santa; I write as the giftee
    raise Http404


@login_required
def thread(request, pk, role):
    santa, i_am_santa = _thread(request, pk, role)
    if request.method == "POST":
        try:
            text = (json.loads(request.body or b"{}").get("text") or "").strip()
        except ValueError:
            text = ""
        if not text:
            return JsonResponse({"error": "Type a message first."}, status=400)
        ChatMessage.objects.create(santa=santa, from_santa=i_am_santa, text=text[:1000])
    after = request.GET.get("after")
    msgs = santa.santa_messages.all()
    if after and after.isdigit():
        msgs = msgs.filter(id__gt=int(after))
    return JsonResponse({"messages": [
        {"id": m.id, "text": m.text, "mine": m.from_santa == i_am_santa,
         "time": m.created_at.isoformat()}
        for m in msgs[:200]
    ]})
