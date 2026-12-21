"""main.py - run this file to start the app."""
from sandbox_game import *
from code_garden import GardenField, audio
from code_garden import SaveData
from quiz_game import QuizWindow
from boss_game import BossWindow
from code_garden import TrophyWindow


# ----------------------------------------------------------------- APP -----
def main():
    root = tk.Tk()
    root.title("Jiji's Code Garden")
    root.minsize(400, 560)
    pick_font(root)
    root.configure(bg=BG)
    root.grid_propagate(False)
    root.grid_rowconfigure(0, weight=1, minsize=120)
    root.grid_rowconfigure(1, weight=0)
    root.grid_columnconfigure(0, weight=1)
    root.geometry("1280x780")
    try:
        root.state("zoomed")
    except Exception:
        pass
    root.update()
    w = max(400, root.winfo_width())
    h = max(560, root.winfo_height())

    save = SaveData()
    audio.init(save)
    root.bind_class("Button", "<ButtonPress-1>", lambda e: audio.sfx("click"), add="+")
    windows = {"brew": None, "quiz": None, "trophies": None, "boss": None}
    last = {"size": None, "job": None}

    def alive(win):
        return win is not None and win.winfo_exists()

    def open_witch_brew(code_str=None):
        existing = windows["brew"]
        if alive(existing):
            existing.lift()
            if code_str:
                existing._set_potion_code(code_str, auto_brew=False)
            return
        windows["brew"] = WitchBrewWindow(
            root,
            initial_code=code_str or reviewer.active_code,
            on_reward=on_brew,
        )

    def on_brew():
        field.stat("brews")
        audio.sfx("brew")
        field.add_xp(10)

    def open_quiz():
        existing = windows["quiz"]
        if alive(existing):
            existing.deiconify()
            existing.lift()
            return

        def closed():
            field.quiz_active = False
            windows["quiz"] = None

        windows["quiz"] = QuizWindow(
            root, field, save,
            info_fn=lambda: reviewer.topic_info(),
            on_reward=lambda xp: field.add_xp(xp),
            on_close=closed,
        )

    def open_trophies():
        audio.sfx("toast")
        existing = windows["trophies"]
        if alive(existing):
            existing.render()
            existing.lift()
            return
        windows["trophies"] = TrophyWindow(root, save, on_close=lambda: windows.update(trophies=None))

    def open_boss():
        existing = windows["boss"]
        if alive(existing):
            existing.deiconify()
            existing.lift()
            return
        windows["boss"] = BossWindow(
            root, field, save,
            on_victory=lambda: root.after(200, lambda: field.end_meltdown(victory=True)),
            on_close=lambda: windows.update(boss=None),
        )

    field = GardenField(
        root,
        width=w,
        height=max(160, h - 190),
        on_open_witch=lambda: open_witch_brew(reviewer.active_code),
        get_code=lambda: reviewer.active_code,
        get_topic=lambda: reviewer.topic_info(),
        save=save,
        on_open_quiz=open_quiz,
        on_open_trophies=open_trophies,
    )
    field.grid(row=0, column=0, sticky="nsew")

    def apply_layout(total_w=None, total_h=None):
        cw = total_w if total_w else max(400, root.winfo_width())
        ch = total_h if total_h else max(560, root.winfo_height())
        rev_h = reviewer.fit(cw, ch)
        root.grid_rowconfigure(1, minsize=rev_h)
        field.rebuild(cw, max(120, ch - rev_h))

    reviewer = CodeReviewerPanel(
        root,
        field,
        on_toggle_size=apply_layout,
        on_open_witch=open_witch_brew,
        on_open_quiz=open_quiz,
        on_open_trophies=open_trophies,
        on_open_boss=open_boss,
    )
    field.on_open_boss = open_boss
    field.on_boss_state = reviewer.set_boss_button
    if field.rad:
        reviewer.set_boss_button(True)
    reviewer.grid(row=1, column=0, sticky="nsew")

    def on_resize(event):
        if event.widget is not root:
            return
        key = (event.width, event.height)
        if key == last["size"]:
            return
        last["size"] = key
        # dragging the window edge fires dozens of events: rebuild the scene once things settle
        if last["job"] is not None:
            root.after_cancel(last["job"])
        last["job"] = root.after(120, lambda: apply_layout(key[0], key[1]))

    def on_close():
        try:
            field.sync_save()
            save.save(force=True)
        finally:
            audio.shutdown()
            root.destroy()

    root.bind("<Key>", reviewer.handle_key)
    root.bind("<Configure>", on_resize)
    root.protocol("WM_DELETE_WINDOW", on_close)
    apply_layout(w, h)
    root.mainloop()


if __name__ == "__main__":
    main()
