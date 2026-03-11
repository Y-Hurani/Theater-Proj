import csv
import math


class Movie:
    def __init__(self, title, duration_hours, is_kids=False, is_arabic=False, is_good=False, is_horror=False, custom_flag=False):
        self.title = title
        self.is_kids = is_kids
        self.is_arabic = is_arabic
        self.is_good = is_good
        self.is_horror = is_horror
        self.custom_flag = custom_flag
        self.duration = math.ceil(duration_hours * 2)  # convert to half-hour slots


def generate_test_csv(filename="movies.csv"):
    """Generate a small fake movie dataset for testing."""
    movies = [
        ("Sit", 2.5, False, True, False, False, False),
        ("Selam", 2, False, True, False, False, False),
        ("FNAF", 2.0, False, False, False, True, False),
        ("Now you see me", 2.0, False, False, False, False, False),
        ("Khayal", 2.0, False, True, False, False, False),
        #("Al Sada", 2.5, False, True, False, False, False),
        #("JJK", 2.0, False, False, False, False, False),
        ("Avater", 3.5, False, False, True, False, False),
    ]

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["title", "duration_hours", "is_kids", "is_arabic", "is_good", "is_horror", "custom_flag"])
        for row in movies:
            writer.writerow(row)
    print(f"✅ Generated {filename} with {len(movies)} movies.")


def read_movies_from_csv(filename="movies.csv"):
    movies = []
    with open(filename, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            movies.append(
                Movie(
                    title=row["title"],
                    duration_hours=float(row["duration_hours"]),
                    is_kids=row["is_kids"].lower() == "true",
                    is_arabic=row["is_arabic"].lower() == "true",
                    is_good=row["is_good"].lower() == "true",
                    is_horror=row["is_horror"].lower() == "true",
                    custom_flag=row["custom_flag"].lower() == "true",
                )
            )
    return movies

def expand_movies_for_schedule(movies, n_theaters, slots_per_day, showings):
    expanded = []
    for movie in movies:
        # max times this movie can fit in all theaters
        max_fit_per_theater = slots_per_day // movie.duration
        allowed = min(showings, max_fit_per_theater * n_theaters)
        for _ in range(allowed):
            expanded.append(movie)
    return expanded

