"""Bảng thông tin kiểu "agent" như video mẫu: thẻ AGENT / STATUS nổi cạnh đầu robot, và khung log terminal.

Khung log ghi lại các sự kiện thật của lượt chơi (thấy tay, buộc dây, đá sắp rơi, bị trúng, đổi trạng
thái...), mỗi dòng hiện ra như đang gõ phím. Chỉ vẽ, không sửa gì trong thế giới vật lý.
"""

from dataclasses import dataclass

import pygame

from src.runner.visuals import load_font

MONO_FONTS = "consolas,cascadiamono,couriernew,dejavusansmono,liberationmono"
ORANGE = (255, 150, 60)
DIM = (120, 130, 150)
TERMINAL_BG = (8, 10, 18)
TYPE_SPEED = 3          # số chữ hiện thêm mỗi khung hình
MAX_LINES = 11


def load_mono(size: int, bold: bool = False) -> pygame.font.Font:
    """Font chữ đều (như terminal); máy không có thì dùng font thường."""
    path = pygame.font.match_font(MONO_FONTS, bold=bold)
    return pygame.font.Font(path, size) if path else load_font(size, bold)


@dataclass
class LogLine:
    text: str
    color: tuple
    born: int           # khung hình lúc dòng này xuất hiện


class TerminalLog:
    """Các dòng log gần nhất, vẽ trong một khung giống cửa sổ terminal."""

    def __init__(self):
        self.lines: list[LogLine] = []
        self.font = load_mono(14)
        self.title_font = load_mono(14, bold=True)

    def clear(self) -> None:
        self.lines.clear()

    def add(self, text: str, color: tuple, frame: int) -> None:
        if self.lines and self.lines[-1].text == text:
            return
        self.lines.append(LogLine(text, color, frame))
        self.lines = self.lines[-MAX_LINES:]

    def draw(self, surface: pygame.Surface, rect: pygame.Rect, frame: int, prompt: str) -> None:
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (*TERMINAL_BG, 175), panel.get_rect(), border_radius=6)
        pygame.draw.rect(panel, (*DIM, 160), panel.get_rect(), width=1, border_radius=6)
        surface.blit(panel, rect)
        title = self.title_font.render(f"robot@hand-magic:~$ {prompt}", True, ORANGE)
        surface.blit(title, (rect.left + 10, rect.top + 7))
        pygame.draw.line(surface, (*DIM,), (rect.left + 8, rect.top + 27), (rect.right - 8, rect.top + 27), 1)
        y = rect.top + 33
        for line in self.lines:
            shown = line.text[: max(0, (frame - line.born) * TYPE_SPEED)]
            surface.blit(self.font.render(shown, True, line.color), (rect.left + 10, y))
            y += 18
        if (frame // 15) % 2 == 0:                       # con trỏ nhấp nháy
            pygame.draw.rect(surface, ORANGE, (rect.left + 10, y + 2, 8, 13))


class AgentTag:
    """Thẻ "AGENT #01 / STATUS" có khung góc, nối bằng một đường gãy tới đầu robot."""

    def __init__(self):
        self.font = load_mono(15, bold=True)

    def draw(self, surface: pygame.Surface, head: tuple[int, int], status: str, status_color: tuple,
             screen_width: int) -> None:
        width, height = 236, 46
        side = -1 if head[0] > 280 else 1                  # để thẻ ở bên có chỗ trống
        left = head[0] - width - 70 if side < 0 else head[0] + 70
        top = head[1] - 120
        left = min(max(left, 8), screen_width - width - 8)
        box = pygame.Rect(left, max(top, 82), width, height)

        shade = pygame.Surface(box.size, pygame.SRCALPHA)
        shade.fill((*TERMINAL_BG, 170))
        surface.blit(shade, box)
        corner = 12                                         # khung chỉ có 4 góc, giống HUD trong video
        corners = [((box.left, box.top), (1, 1)), ((box.right - 1, box.top), (-1, 1)),
                   ((box.left, box.bottom - 1), (1, -1)), ((box.right - 1, box.bottom - 1), (-1, -1))]
        for (x, y), (dx, dy) in corners:
            pygame.draw.line(surface, ORANGE, (x, y), (x + dx * corner, y), 2)
            pygame.draw.line(surface, ORANGE, (x, y), (x, y + dy * corner), 2)
        surface.blit(self.font.render("AGENT #01: R0B0T-R01", True, ORANGE), (box.left + 10, box.top + 5))
        surface.blit(self.font.render(f"STATUS: {status}", True, status_color), (box.left + 10, box.top + 24))

        start = (box.right, box.bottom - 10) if side < 0 else (box.left, box.bottom - 10)
        elbow = (head[0] + 24 * side, start[1])             # đường gãy: ngang tới gần đầu rồi chéo xuống
        pygame.draw.line(surface, ORANGE, start, elbow, 1)
        pygame.draw.line(surface, ORANGE, elbow, head, 1)
        pygame.draw.circle(surface, ORANGE, head, 3)
