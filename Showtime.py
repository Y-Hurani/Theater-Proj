class Showtime:
    def __init__(self, movie, theater, start_time):
        self.movie = movie
        self.theater = theater
        self.start_time = start_time
        self.end_time = start_time + movie.duration
