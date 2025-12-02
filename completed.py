import tkinter as tk
import winsound


class GameObject(object):
    def __init__(self, canvas, item):
        self.canvas = canvas
        self.item = item

    def get_position(self):
        return self.canvas.coords(self.item)

    def move(self, x, y):
        self.canvas.move(self.item, x, y)

    def delete(self):
        self.canvas.delete(self.item)


class Ball(GameObject):
    def __init__(self, canvas, x, y):
        self.radius = 10
        self.direction = [1, -1]
        # nilai awal, nanti dioverride oleh Game.update_ball_speed()
        self.speed = 5
        item = canvas.create_oval(
            x - self.radius, y - self.radius,
            x + self.radius, y + self.radius,
            fill='white'
        )
        super().__init__(canvas, item)

    def update(self):
        coords = self.get_position()
        width = self.canvas.winfo_width()

        # pantul kiri-kanan
        if coords[0] <= 0 or coords[2] >= width:
            self.direction[0] *= -1

        # pantul atas
        if coords[1] <= 0:
            self.direction[1] *= -1

        x = self.direction[0] * self.speed
        y = self.direction[1] * self.speed
        self.move(x, y)

    def collide(self, game_objects):
        coords = self.get_position()
        x_center = (coords[0] + coords[2]) * 0.5

        if len(game_objects) > 1:
            self.direction[1] *= -1

        elif len(game_objects) == 1:
            obj = game_objects[0]
            oc = obj.get_position()

            # deteksi pantulan ke kiri-kanan paddle
            if x_center > oc[2]:
                self.direction[0] = 1
            elif x_center < oc[0]:
                self.direction[0] = -1
            else:
                self.direction[1] *= -1

        for obj in game_objects:
            if isinstance(obj, Brick):
                obj.hit()


class Paddle(GameObject):
    def __init__(self, canvas, x, y):
        self.width = 150
        self.height = 10
        self.ball = None
        item = canvas.create_rectangle(
            x - self.width / 2, y - self.height / 2,
            x + self.width / 2, y + self.height / 2,
            fill='#FFB643'
        )
        super().__init__(canvas, item)

    def set_ball(self, ball):
        self.ball = ball

    def move(self, offset):
        coords = self.get_position()
        width = self.canvas.winfo_width()

        if coords[0] + offset >= 0 and coords[2] + offset <= width:
            super().move(offset, 0)
            if self.ball is not None:
                self.ball.move(offset, 0)


class Brick(GameObject):
    def __init__(self, canvas, x, y, powerup=False):
        self.width = 75
        self.height = 20    
        self.powerup = powerup

        # tema batu bata + varian powerup
        if powerup:
            fill_color = '#D9A066'   # batu bata emas (power)
            outline_color = '#8C5223'
        else:
            fill_color = '#B55239'   # batu bata biasa
            outline_color = '#7A311F'

        item = canvas.create_rectangle(
            x - self.width / 2, y - self.height / 2,
            x + self.width / 2, y + self.height / 2,
            fill=fill_color,
            outline=outline_color,
            width=2,
            tags="brick"
        )
        super().__init__(canvas, item)

    def hit(self):
        # setiap kena bola, langsung hancur dan tambah score
        game = getattr(self.canvas, "game", None)
        if game:
            game.add_score(10)
            game.play_beep(freq=900, dur=40)

            # kalau brick ini powerup → spawn bola ekstra
            if self.powerup:
                x1, y1, x2, y2 = self.get_position()
                cx = (x1 + x2) / 2
                cy = (y1 + y2) / 2
                game.spawn_extra_balls(cx, cy, count=2)

        self.delete()


class Game(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.lives = 3
        self.score = 0
        self.level = 1
        self.running = False
        self.is_paused = False

        self.width = 900
        self.height = 700

        self.canvas = tk.Canvas(
            self, bg="#1f2335", width=self.width, height=self.height
        )
        self.canvas.pack()
        self.pack()

        # simpan referensi game di canvas
        self.canvas.game = self

        self.items = {}
        # sekarang game bisa banyak bola
        self.balls = []

        # base speed bola (nanti dikali faktor per level)
        self.base_ball_speed = 5

        # paddle
        self.paddle = Paddle(self.canvas, self.width / 2, self.height - 25)
        self.items[self.paddle.item] = self.paddle

        # brick awal
        self.create_bricks_pattern()

        # teks atas: lives & level
        self.hud = None
        # teks tengah: bisa pesan / bisa score, tergantung mode
        self.text = None
        self.pause_text = None
        self.score_display_mode = False  # False = pesan, True = angka score

        # kontrol paddle smooth
        self.paddle_speed = 8
        self.move_left = False
        self.move_right = False

        self.canvas.focus_set()
        self.bind_controls()

        self.setup_game()

        # loop untuk gerakkan paddle terus, bahkan sebelum game start
        self.paddle_loop()

    def play_beep(self, freq=800, dur=50):
        """Bunyi beep sederhana (tanpa file)."""
        try:
            winsound.Beep(freq, dur)
        except RuntimeError:
            pass

    # === INPUT CONTROL (keyboard + mouse) ===
    def bind_controls(self):
        # keyboard
        self.canvas.bind("<KeyPress-Left>", self.on_key_press)
        self.canvas.bind("<KeyPress-Right>", self.on_key_press)
        self.canvas.bind("<KeyRelease-Left>", self.on_key_release)
        self.canvas.bind("<KeyRelease-Right>", self.on_key_release)

        self.canvas.bind("<KeyPress-a>", self.on_key_press)
        self.canvas.bind("<KeyPress-d>", self.on_key_press)
        self.canvas.bind("<KeyRelease-a>", self.on_key_release)
        self.canvas.bind("<KeyRelease-d>", self.on_key_release)

        # game control
        self.canvas.bind("<space>", lambda _: self.start_game())
        self.canvas.bind("p", lambda _: self.toggle_pause())
        self.canvas.bind("r", lambda _: self.reset_game())

        # mouse control
        self.canvas.bind("<Motion>", self.on_mouse_move)

    def on_key_press(self, event):
        if event.keysym in ("Left", "a", "A"):
            self.move_left = True
        elif event.keysym in ("Right", "d", "D"):
            self.move_right = True

    def on_key_release(self, event):
        if event.keysym in ("Left", "a", "A"):
            self.move_left = False
        elif event.keysym in ("Right", "d", "D"):
            self.move_right = False

    def on_mouse_move(self, event):
        # paddle mengikuti posisi X mouse
        p = self.paddle.get_position()
        center = (p[0] + p[2]) / 2
        dx = event.x - center
        self.paddle.move(dx)

    def update_paddle(self):
        dx = 0
        if self.move_left:
            dx -= self.paddle_speed
        if self.move_right:
            dx += self.paddle_speed

        if dx != 0:
            self.paddle.move(dx)

    def paddle_loop(self):
        # loop khusus untuk paddle, selalu jalan
        self.update_paddle()
        self.after(30, self.paddle_loop)

    # === BRICKS PATTERN: semua brick 1-hit, sebagian powerup ===
    def create_bricks_pattern(self):
        start_y = 60
        rows = 7
        index = 0
        for row in range(rows):
            y = start_y + row * 25
            # susunan zigzag sedikit biar menarik
            offset = 0 if row % 2 == 0 else 37.5
            for x in range(5, self.width - 5, 75):
                powerup = (index % 7 == 0)  # setiap brick ke-7 adalah power brick
                self.add_brick(x + 37.5 + offset, y, powerup)
                index += 1

    def add_brick(self, x, y, powerup=False):
        brick = Brick(self.canvas, x, y, powerup=powerup)
        self.items[brick.item] = brick

    # === BALL MANAGEMENT ===
    def clear_balls(self):
        for b in self.balls:
            b.delete()
        self.balls = []
        self.paddle.ball = None

    def add_ball(self, x=None, y=None, attach_to_paddle=False):
        if x is None or y is None:
            paddle_coords = self.paddle.get_position()
            x = (paddle_coords[0] + paddle_coords[2]) / 2
            y = self.height - 55


        ball = Ball(self.canvas, x, y)
        self.balls.append(ball)

        if attach_to_paddle:
            self.paddle.set_ball(ball)

    def spawn_extra_balls(self, x, y, count=2):
        # spawn beberapa bola dari posisi brick powerup
        for i in range(count):
            ball = Ball(self.canvas, x, y)
            # arah berbeda-beda dikit
            if i % 2 == 0:
                ball.direction = [1, -1]
            else:
                ball.direction = [-1, -1]
            self.balls.append(ball)
        # samakan speed dengan level saat ini
        self.update_ball_speed()

    # === GAME SETUP ===
    def setup_game(self):
        self.clear_balls()
        self.add_ball(attach_to_paddle=True)
        self.update_ball_speed()
        self.update_hud_text()             # Lives + Level di atas
        self.set_message("Press SPACE to Start", "28")  # pesan tengah

    def update_ball_speed(self):
        """Set kecepatan bola berdasarkan level (per level konsisten)."""
        # === SPEED KHUSUS PER LEVEL ===
        if self.level == 1:
            factor = 1.9   # level 1
        elif self.level == 2:
            factor = 2.5   # level 2 lebih cepat
        else:
            # level 3 dst: naik pelan-pelan
            factor = 3.3 + 0.9 * (self.level - 3)

        for ball in self.balls:
            ball.speed = self.base_ball_speed * factor

    def draw_text(self, x, y, text, size="40"):
        # font pixel style
        return self.canvas.create_text(
            x, y, text=text, font=("Terminal", size), fill="white"
        )

    # === TEXT TENGAH: pesan / score ===
    def set_message(self, text, size="28"):
        # hapus teks tengah lama (score atau pesan)
        if self.text is not None:
            self.canvas.delete(self.text)
            self.text = None

        # buat pesan baru di tengah layar
        self.text = self.draw_text(self.width / 2, self.height / 2, text, size)
        # letakkan teks di belakang bola & brick
        self.canvas.tag_lower(self.text)
        self.score_display_mode = False

    def show_score_center(self):
        # hapus teks lama (misal: Press SPACE)
        if self.text is not None:
            self.canvas.delete(self.text)

        # tampilkan angka score di posisi yang sama
        self.text = self.canvas.create_text(
            self.width / 2,
            self.height / 2,
            text=str(self.score),
            font=("Terminal", 150),
            fill="#FF6EC7"   # warna score di tengah
        )
        # score di belakang bola & brick
        self.canvas.tag_lower(self.text)
        self.score_display_mode = True

    def update_score_center(self):
        if self.score_display_mode and self.text is not None:
            self.canvas.itemconfig(self.text, text=str(self.score))

    # === HUD ATAS: Lives & Level ===
    def update_hud_text(self):
        t = f"Lives: {self.lives}   Level: {self.level}"
        if self.hud is None:
            self.hud = self.draw_text(self.width / 2, 20, t, "16")
        else:
            self.canvas.itemconfig(self.hud, text=t)

    def add_score(self, value):
        self.score += value
        self.update_score_center()

    # === GAME FLOW ===
    def start_game(self):
        if self.running:
            return
        if not self.balls:
            return

        self.running = True

        # ganti "Press SPACE to Start" menjadi angka score di posisi yang sama
        self.show_score_center()

        # lepas bola dari paddle
        self.paddle.ball = None
        self.game_loop()

    def toggle_pause(self):
        if not self.running:
            return

        self.is_paused = not self.is_paused

        if self.is_paused:
            self.pause_text = self.draw_text(
                self.width / 2, self.height / 2 + 40, "PAUSED", "28"
            )
        else:
            if self.pause_text:
                self.canvas.delete(self.pause_text)
            self.pause_text = None
            self.game_loop()

    def reset_game(self):
        self.lives = 3
        self.score = 0
        self.level = 1
        self.running = False
        self.is_paused = False

        # reset paddle posisi ke tengah
        p = self.paddle.get_position()
        center = (p[0] + p[2]) / 2
        self.paddle.move(self.width / 2 - center)

        # hapus semua brick
        for item, obj in list(self.items.items()):
            if isinstance(obj, Brick):
                obj.delete()
                del self.items[item]

        self.create_bricks_pattern()
        self.setup_game()

    # === GAME LOOP ===
    def game_loop(self):
        if self.is_paused or not self.running:
            return

        # update dan cek setiap bola
        for ball in self.balls[:]:
            # kalau bola keluar bawah layar, hapus bola
            if ball.get_position()[3] >= self.height:
                ball.delete()
                self.balls.remove(ball)
                continue

            # cek collision
            self.check_collisions(ball)

            # update posisi bola
            ball.update()
            # pastikan bola di atas teks
            self.canvas.tag_raise(ball.item)

        # kalau semua bola habis → kehilangan nyawa
        if not self.balls:
            self.lives -= 1
            self.update_hud_text()
            self.running = False

            if self.lives < 0:
                self.set_message("GAME OVER! Press R to Restart", "20")
                self.play_beep(freq=200, dur=300)
                return

            self.after(1000, self.setup_game)
            return

        # selesai 1 level kalau brick habis
        if len(self.canvas.find_withtag("brick")) == 0:
            self.running = False
            self.set_message("Level Cleared!", "28")
            self.play_beep(freq=1000, dur=150)
            self.after(1200, self.next_level)
            return

        self.after(30, self.game_loop)

    def next_level(self):
        self.level += 1

        # hapus brick lama
        for item, obj in list(self.items.items()):
            if isinstance(obj, Brick):
                obj.delete()
                del self.items[item]

        self.create_bricks_pattern()
        self.setup_game()
        self.set_message(f"Level {self.level} - Press SPACE", "24")

    def check_collisions(self, ball):
        ball_coords = ball.get_position()
        items = self.canvas.find_overlapping(*ball_coords)
        objects = [self.items[i] for i in items if i in self.items]
        ball.collide(objects)


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Break the Bricks - Power Brick Edition")
    game = Game(root)
    root.mainloop()
