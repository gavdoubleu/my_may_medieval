class FakePerson:
    def __init__(self, age):
        self.age = age
        self.activity_map = {}


class FakeVenue:
    def __init__(self, venue_id, venue_type, geo_unit, properties=None):
        self.id = venue_id
        self.venue_type = venue_type
        self.geo_unit = geo_unit
        self.properties = properties or {}
        self.subsets = {}

    def migrate_subsets_to(self, other_venue):
        pass

    def add_to_subset(self, person, subset_key=None, activity_name=None):
        self.subsets.setdefault(subset_key, []).append(person)
        person.activity_map.setdefault(activity_name, []).append(self)


class FakeGeoUnit:
    def __init__(self, id, name, lat, lon, num_households=0, num_people=0, people=None):
        self.id = id
        self.name = name
        self.coordinates = (lat, lon)
        self.venues = [FakeVenue(f"household_{i}", "household", self) for i in range(num_households)]
        self.people = people if people is not None else [object() for _ in range(num_people)]

    def get_venues_by_type(self, venue_type):
        return [venue for venue in self.venues if venue.venue_type == venue_type]

    def get_people(self):
        return self.people


class FakeGeography:
    def __init__(self, geo_units):
        self.levels = ["geo_unit"]
        self._geo_units_by_name = {geo_unit.name: geo_unit for geo_unit in geo_units}

    def get_units_by_level(self, level):
        return self._geo_units_by_name


class FakeVenueManager:
    def __init__(self):
        self._next_venue_id = 0
        self.created_venues = []

    def create_venue(self, venue_type, geo_unit, properties=None):
        self._next_venue_id += 1
        venue = FakeVenue(self._next_venue_id, venue_type, geo_unit, properties=properties)
        self.created_venues.append(venue)
        geo_unit.venues.append(venue)
        return venue

    def remove_venue(self, venue):
        if venue in self.created_venues:
            self.created_venues.remove(venue)
        venue.geo_unit.venues.remove(venue)


class FakeWorld:
    def __init__(self, geo_units):
        self.geography = FakeGeography(geo_units)
        self.venues = FakeVenueManager()
