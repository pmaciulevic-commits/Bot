import discord
from discord import app_commands
from discord.ext import commands, tasks
import json
from datetime import datetime

import os

TOKEN = os.environ.get("TOKEN")
LOG_CHANNEL_ID = 1466150388150440075
WEEKLY_CHANNEL_ID = 1471536573702082795

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

DATA_FILE = "activity.json"


# ---------------- ФАЙЛ ----------------

def load_data():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


# ---------------- VIEW ----------------

class ReportView(discord.ui.View):
    def __init__(self, event_name, author):
        super().__init__(timeout=300)
        self.event_name = event_name
        self.author = author
        self.selected_members = []

    @discord.ui.select(
        cls=discord.ui.UserSelect,
        placeholder="Выберите участников МП",
        min_values=1,
        max_values=25
    )
    async def select_users(self, interaction: discord.Interaction, select: discord.ui.UserSelect):
        self.selected_members = select.values
        await interaction.response.send_message(
            f"✅ Выбрано участников: {len(self.selected_members)}",
            ephemeral=True
        )

    @discord.ui.button(label="📤 Отправить отчёт", style=discord.ButtonStyle.red)
    async def send_report(self, interaction: discord.Interaction, button: discord.ui.Button):

        if interaction.user != self.author:
            await interaction.response.send_message(
                "❌ Только создатель отчёта может отправить его.",
                ephemeral=True
            )
            return

        if not self.selected_members:
            await interaction.response.send_message(
                "❌ Выберите участников!",
                ephemeral=True
            )
            return

        data = load_data()

        # Подсчёт активности
        for member in self.selected_members:
            user_id = str(member.id)
            if user_id in data:
                data[user_id]["count"] += 1
            else:
                data[user_id] = {
                    "name": member.name,
                    "count": 1
                }

        save_data(data)

        # Создаём embed
        embed = discord.Embed(
            title="📑 Отчёт по семейному МП",
            color=discord.Color.red(),
            timestamp=datetime.utcnow()
        )

        embed.add_field(name="📌 Название МП", value=self.event_name, inline=False)
        embed.add_field(name="👤 Заполнил", value=self.author.mention, inline=False)
        embed.add_field(
            name="👥 Участники",
            value="\n".join([member.mention for member in self.selected_members]),
            inline=False
        )

        log_channel = bot.get_channel(LOG_CHANNEL_ID)
        await log_channel.send(embed=embed)

        await interaction.response.send_message("✅ Отчёт отправлен!", ephemeral=True)
        self.stop()


# ---------------- КОМАНДА ----------------

@bot.tree.command(name="family_report", description="Создать отчёт по МП")
@app_commands.describe(event_name="Название мероприятия")
async def family_report(interaction: discord.Interaction, event_name: str):

    view = ReportView(event_name, interaction.user)

    await interaction.response.send_message(
        "Выберите участников и нажмите отправить:",
        view=view,
        ephemeral=True
    )

@bot.tree.command(name="current_report", description="Показать текущий рейтинг семьи")
async def current_report(interaction: discord.Interaction):
    data = load_data()
    if not data:
        await interaction.response.send_message("📭 Пока нет активности.", ephemeral=True)
        return

    sorted_data = sorted(data.items(), key=lambda x: x[1]["count"], reverse=True)
    embed = discord.Embed(
        title="🏆 Текущий рейтинг активности семьи",
        color=discord.Color.gold(),
        timestamp=datetime.utcnow()
    )

    description = ""
    for position, (user_id, info) in enumerate(sorted_data, start=1):
        if position == 1:
            medal = "🥇"
        elif position == 2:
            medal = "🥈"
        elif position == 3:
            medal = "🥉"
        else:
            medal = "▫"
        description += f"{medal} **{position}. {info['name']}** — {info['count']} МП\n"

    embed.description = description
    await interaction.response.send_message(embed=embed, ephemeral=False)


# ---------------- НЕДЕЛЬНЫЙ РЕЙТИНГ ----------------

@tasks.loop(hours=168)
async def weekly_report():

    await bot.wait_until_ready()
    channel = bot.get_channel(WEEKLY_CHANNEL_ID)
    data = load_data()

    if not data:
        await channel.send("За эту неделю активности не было.")
        return

    sorted_data = sorted(data.items(), key=lambda x: x[1]["count"], reverse=True)

    embed = discord.Embed(
        title="🏆 Недельный рейтинг активности",
        color=discord.Color.gold(),
        timestamp=datetime.utcnow()
    )

    description = ""

    for position, (user_id, info) in enumerate(sorted_data, start=1):

        if position == 1:
            medal = "🥇"
        elif position == 2:
            medal = "🥈"
        elif position == 3:
            medal = "🥉"
        else:
            medal = "▫"

        description += f"{medal} **{position}. {info['name']}** — {info['count']} МП\n"

    embed.description = description

    await channel.send(embed=embed)

    save_data({})


@bot.event
async def on_ready():
    await bot.tree.sync()
    weekly_report.start()
    print(f"Бот запущен как {bot.user}")


bot.run(TOKEN)


