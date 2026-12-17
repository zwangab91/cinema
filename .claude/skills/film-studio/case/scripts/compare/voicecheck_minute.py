"""studio.voicecheck on the poem units of the test minute only (15-17): the takes there, cut into their parts."""
import sys
sys.path.insert(0, "/home/user/cinema")
from studio import load_film, voicecheck
film = load_film("/home/user/cinema/films/tianmu")
film.POEM = [u for u in film.POEM if u[0] in (15, 16, 17)]
film.DIALOGUE = {}
import torch
torch.set_num_threads(3)
voicecheck.run(film)
