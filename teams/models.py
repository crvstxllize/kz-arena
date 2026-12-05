from django.db import models

from core.utils import generate_unique_slug
from taxonomy.fields import DisciplineCodeField
from taxonomy.registry import discipline_choices


class Team(models.Model):
    KIND_SPORT = "sport"
    KIND_ESPORT = "esport"
    CONTENT_KIND_CHOICES = [
        (KIND_SPORT, "Спорт"),
        (KIND_ESPORT, "Киберспорт"),
    ]

    DISCIPLINE_FOOTBALL = "football"
    DISCIPLINE_BASKETBALL = "basketball"
    DISCIPLINE_VOLLEYBALL = "volleyball"
    DISCIPLINE_BOXING = "boxing"
    DISCIPLINE_WRESTLING = "wrestling"
    DISCIPLINE_HOCKEY = "hockey"
    DISCIPLINE_FUTSAL = "futsal"
    DISCIPLINE_TENNIS = "tennis"
    DISCIPLINE_CS2 = "cs2"
    DISCIPLINE_DOTA2 = "dota2"
    DISCIPLINE_PUBG = "pubg"
    DISCIPLINE_CHOICES = [
        (DISCIPLINE_FOOTBALL, "Футбол"),
        (DISCIPLINE_BASKETBALL, "Баскетбол"),
        (DISCIPLINE_VOLLEYBALL, "Волейбол"),
        (DISCIPLINE_BOXING, "Бокс"),
        (DISCIPLINE_WRESTLING, "Борьба"),
        (DISCIPLINE_HOCKEY, "Хоккей"),
        (DISCIPLINE_FUTSAL, "Футзал"),
        (DISCIPLINE_TENNIS, "Теннис"),
        (DISCIPLINE_CS2, "CS2"),
        (DISCIPLINE_DOTA2, "Dota 2"),
        (DISCIPLINE_PUBG, "PUBG"),
    ]

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    kind = models.CharField(max_length=20, choices=CONTENT_KIND_CHOICES)
    discipline = DisciplineCodeField(max_length=20, blank=True)

    def get_discipline_display(self):
        names = dict(discipline_choices(self.DISCIPLINE_CHOICES, include_inactive=True))
        return names.get(self.discipline, self.discipline)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="logos/", blank=True, null=True)
    country = models.CharField(max_length=80, default="Kazakhstan")
    city = models.CharField(max_length=120, blank=True)
    source_url = models.URLField(blank=True)
    source_updated_at = models.DateTimeField(blank=True, null=True)
    is_manual = models.BooleanField(default=True)
    is_example = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        indexes = [
            models.Index(fields=["kind", "discipline"]),
            models.Index(fields=["is_manual", "is_active"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(self, self.name)
        super().save(*args, **kwargs)

    @property
    def is_guest(self):
        return self.slug.startswith("guest-")

    def __str__(self):
        return self.name


class Player(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="players",
    )
    photo = models.ImageField(upload_to="players/", blank=True, null=True)
    position = models.CharField(max_length=120, blank=True)
    bio = models.TextField(blank=True)
    source_url = models.URLField(blank=True)
    last_verified_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ("name",)
        indexes = [models.Index(fields=["name"])]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
