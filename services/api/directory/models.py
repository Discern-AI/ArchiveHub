"""The directory of historians, researchers, archivists, societies and services, and
enquiries to them (SPEC §3.4). Contact details are never shown: people write through
ArchiveHub, so either side can block the other and messages can be reported."""

from django.conf import settings
from django.db import models

from core.models import BaseModel


class ListingKind(models.TextChoices):
    HISTORIAN = "historian", "Local historian"
    GENEALOGIST = "genealogist", "Genealogist or family historian"
    RESEARCHER = "researcher", "Record researcher"
    ARCHIVIST = "archivist", "Archivist or librarian"
    SOCIETY = "society", "Society or group"
    SPEAKER = "speaker", "Speaker or guide"
    SERVICE = "service", "Other service"


OFFERS = {
    "enquiries": "Answers questions",
    "research": "Research for you",
    "talks": "Talks",
    "walks": "Guided walks",
    "transcription": "Transcription",
    "photo_dating": "Dating photos",
    "house_history": "House histories",
    "membership": "Membership",
}


class ListingStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    LIVE = "live", "Listed"
    HIDDEN = "hidden", "Hidden by a moderator"


class Listing(BaseModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="listings"
    )
    kind = models.CharField(max_length=20, choices=ListingKind.choices)
    name = models.CharField(max_length=150)
    summary = models.TextField(max_length=2000)
    topics = models.JSONField(default=list, blank=True)
    period = models.CharField(max_length=100, blank=True)  # e.g. "1700–1950"
    offers = models.JSONField(default=list, blank=True)
    fees = models.CharField(max_length=300, blank=True)
    availability = models.CharField(max_length=300, blank=True)
    # Coverage: a named area with a centre and radius, drawn on the map.
    area_name = models.CharField(max_length=150)
    latitude = models.FloatField()
    longitude = models.FloatField()
    radius_km = models.PositiveIntegerField(default=15)
    accepts_enquiries = models.BooleanField(default=True)
    status = models.CharField(
        max_length=10, choices=ListingStatus.choices, default=ListingStatus.DRAFT
    )
    hidden_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class EnquiryStatus(models.TextChoices):
    OPEN = "open", "Open"
    CLOSED = "closed", "Closed"


class Enquiry(BaseModel):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="enquiries")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enquiries_sent"
    )
    subject = models.CharField(max_length=200)
    status = models.CharField(
        max_length=10, choices=EnquiryStatus.choices, default=EnquiryStatus.OPEN
    )
    last_message_at = models.DateTimeField()
    unread_by_owner = models.BooleanField(default=True)
    unread_by_sender = models.BooleanField(default=False)

    class Meta:
        ordering = ["-last_message_at"]


class EnquiryMessage(BaseModel):
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    body = models.TextField(max_length=5000)
    hidden = models.BooleanField(default=False)  # by a moderator, after a report

    class Meta:
        ordering = ["created_at"]
