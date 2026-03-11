class Schedule:
    def __init__(self, movies, n_theaters=2, start_time=12, end_time=21.5, is_weekend=False):
        self.n_theaters = n_theaters
        self.start_time = start_time
        self.end_time = end_time
        self.all_movies = movies
        self.is_weekend = 1
        self.count  =0

        # Slots represent possible start times only
        self.slots_per_day = int((end_time - start_time) * 2) + 1
        self.grid = [[None for _ in range(self.slots_per_day)] for _ in range(n_theaters)]


        # latest allowed *start* slot (not end)
        self.latest_start_slot = self.slots_per_day

    def is_free(self, theater, start_slot, duration=None):
        """Check if the start slot is free in the given theater."""
        return self.grid[theater][start_slot] is None

    # Each slot = 0.5 hr
    def overlaps(self, theater, start_slot, movie):
        """Return True if a movie starting at start_slot would overlap any existing movie in theater."""
        new_start = start_slot
        new_end = start_slot + int(movie.duration)  # duration in half-hour slots

        for i, m in enumerate(self.grid[theater]):
            if m is None:
                continue
            existing_start = i
            existing_end = i + int(m.duration)
            # Check for any overlap
            if not (new_end <= existing_start or new_start >= existing_end):
                return True
        return False


    def place_movie(self, movie, theater, start_slot):
        """Place movie at a start slot (only one slot per showing)."""
        self.grid[theater][start_slot] = movie
        self.count += 1

    def remove_movie(self, movie, theater, start_slot):
        """Remove movie from a start slot."""
        self.grid[theater][start_slot] = None
        self.count -= 1

    def count_showings(self, movie):
        """Count how many times the movie has been scheduled (start slots only)."""
        return sum(row.count(movie) for row in self.grid)

    def valid_counts(self, showing_per_movie):
        if self.count <= 11:
            return False
        for movie in self.all_movies:
            c = self.count_showings(movie)
            if movie.is_arabic:
                if c < showing_per_movie:
                    return False
            elif movie.custom_flag:
                if c < 2:
                    return False
            else:
                if c < 1:
                    return False
        return True
    def copy(self):
        cop = Schedule(self.all_movies, self.n_theaters, self.start_time, self.end_time, self.is_weekend)
        cop.grid = [row[:] for row in self.grid]
        return cop
    
    def clear_grid(self):
        """Remove all movie placements but keep schedule settings."""
        self.grid = [[None for _ in range(self.slots_per_day)] for _ in range(self.n_theaters)]
