import asyncio
import pygame
import numpy as np
import math
import sys

# --- INICIALIZAÇÃO ---
pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()

LARGURA, ALTURA = 800, 600
TELA = pygame.display.set_mode((LARGURA, ALTURA))
pygame.display.set_caption("Super Python Bros - Fase 1")
RELOGIO = pygame.time.Clock()
FPS = 60

# --- CORES ---
CEU = (107, 140, 255)
CHAO_TOPO = (0, 168, 0)
CHAO_TERRA = (200, 76, 12)
TIJOLO = (180, 50, 20)
BLOCO_OURO = (255, 200, 0)
BLOCO_USADO = (130, 110, 90)
VERMELHO_JOGADOR = (230, 30, 30)
AZUL_MACACAO = (20, 60, 200)
PELE = (255, 200, 150)
INIMIGO_COR = (140, 60, 10)
COGUMELO_COR = (255, 40, 40)
BANDEIRA_MASTRO = (220, 220, 220)
BANDEIRA_COR = (50, 220, 50)
BRANCO = (255, 255, 255)
PRETO = (0, 0, 0)

# --- SINTETIZADOR DE ÁUDIO (8-BITS SEM ARQUIVOS EXTERNOS) ---
class Sintetizador:
    def __init__(self):
        self.sample_rate = 44100
        self.ativo = True
        try:
            self.som_pulo = self._gerar_sweep(250, 600, 0.15, 0.2)
            self.som_moeda = self._gerar_moeda()
            self.som_powerup = self._gerar_arpejo([330, 392, 659, 523, 587, 784], 0.06, 0.25)
            self.som_dano = self._gerar_sweep(400, 120, 0.25, 0.3)
            self.som_stomp = self._gerar_sweep(180, 60, 0.1, 0.25)
            self.musica_bgm = self._gerar_trilha_sonora()
        except Exception:
            self.ativo = False

    def tocar(self, som, loops=0):
        if self.ativo:
            try:
                som.play(loops=loops)
            except Exception:
                pass

    def parar_musica(self):
        if self.ativo:
            try:
                self.musica_bgm.stop()
            except Exception:
                pass

    def _onda_quadrada(self, freq, duracao, volume=0.2):
        t = np.linspace(0, duracao, int(self.sample_rate * duracao), False)
        onda = np.sign(np.sin(2 * np.pi * freq * t)) * volume
        fade = int(self.sample_rate * 0.005)
        if len(onda) > fade * 2:
            onda[:fade] *= np.linspace(0, 1, fade)
            onda[-fade:] *= np.linspace(1, 0, fade)
        return onda

    def _to_sound(self, mono_array):
        audio = np.int16(np.clip(mono_array, -1.0, 1.0) * 32767)
        stereo = np.column_stack((audio, audio))
        return pygame.sndarray.make_sound(stereo)

    def _gerar_sweep(self, f_ini, f_fim, duracao, volume):
        t = np.linspace(0, duracao, int(self.sample_rate * duracao), False)
        freqs = np.linspace(f_ini, f_fim, len(t))
        fase = np.cumsum(2 * np.pi * freqs / self.sample_rate)
        onda = np.sign(np.sin(fase)) * volume
        return self._to_sound(onda)

    def _gerar_moeda(self):
        n1 = self._onda_quadrada(987.77, 0.07, 0.2)
        n2 = self._onda_quadrada(1318.51, 0.22, 0.2)
        return self._to_sound(np.concatenate([n1, n2]))

    def _gerar_arpejo(self, notas, tempo_nota, volume):
        partes = [self._onda_quadrada(n, tempo_nota, volume) for n in notas]
        return self._to_sound(np.concatenate(partes))

    def _gerar_trilha_sonora(self):
        notas = [
            (659, 0.15), (659, 0.15), (0, 0.15), (659, 0.15),
            (0, 0.15), (523, 0.15), (659, 0.30), (784, 0.30),
            (0, 0.30), (392, 0.30), (0, 0.30),
            (523, 0.22), (0, 0.08), (392, 0.22), (0, 0.08), (330, 0.22),
            (0, 0.08), (440, 0.15), (494, 0.15), (466, 0.15), (440, 0.15),
            (392, 0.20), (659, 0.20), (784, 0.20), (880, 0.30),
            (698, 0.15), (784, 0.15), (0, 0.15), (659, 0.15),
            (523, 0.15), (587, 0.15), (494, 0.30)
        ]
        trilha = []
        for freq, dur in notas:
            if freq == 0:
                trilha.append(np.zeros(int(self.sample_rate * dur)))
            else:
                trilha.append(self._onda_quadrada(freq, dur, 0.08))
        return self._to_sound(np.concatenate(trilha))

AUDIO = Sintetizador()

# --- CLASSES DO JOGO ---
class Jogador:
    def __init__(self, x, y):
        self.grande = False
        self.largura = 32
        self.altura = 36
        self.rect = pygame.Rect(x, y, self.largura, self.altura)
        self.vel_x = 0
        self.vel_y = 0
        self.velocidade = 5.5
        self.forca_pulo = -14.5
        self.gravidade = 0.75
        self.no_chao = False
        self.invencivel_timer = 0
        self.direcao = 1

    def mudar_tamanho(self, ficar_grande):
        if ficar_grande and not self.grande:
            self.grande = True
            self.rect.y -= 24
            self.rect.height = 60
            AUDIO.tocar(AUDIO.som_powerup)
        elif not ficar_grande and self.grande:
            self.grande = False
            self.rect.y += 24
            self.rect.height = 36
            self.invencivel_timer = 90
            AUDIO.tocar(AUDIO.som_dano)

    def atualizar(self, blocos):
        teclas = pygame.key.get_pressed()
        self.vel_x = 0

        if teclas[pygame.K_LEFT] or teclas[pygame.K_a]:
            self.vel_x = -self.velocidade
            self.direcao = -1
        if teclas[pygame.K_RIGHT] or teclas[pygame.K_d]:
            self.vel_x = self.velocidade
            self.direcao = 1

        if (teclas[pygame.K_SPACE] or teclas[pygame.K_UP] or teclas[pygame.K_w]) and self.no_chao:
            self.vel_y = self.forca_pulo
            self.no_chao = False
            AUDIO.tocar(AUDIO.som_pulo)

        self.rect.x += self.vel_x
        if self.rect.left < 0:
            self.rect.left = 0

        for bloco in blocos:
            if self.rect.colliderect(bloco.rect):
                if self.vel_x > 0:
                    self.rect.right = bloco.rect.left
                elif self.vel_x < 0:
                    self.rect.left = bloco.rect.right

        self.vel_y += self.gravidade
        if self.vel_y > 15:
            self.vel_y = 15
        self.rect.y += self.vel_y
        self.no_chao = False

        bloco_atingido_cabeca = None
        for bloco in blocos:
            if self.rect.colliderect(bloco.rect):
                if self.vel_y > 0:
                    self.rect.bottom = bloco.rect.top
                    self.vel_y = 0
                    self.no_chao = True
                elif self.vel_y < 0:
                    self.rect.top = bloco.rect.bottom
                    self.vel_y = 0
                    bloco_atingido_cabeca = bloco

        if self.invencivel_timer > 0:
            self.invencivel_timer -= 1

        return bloco_atingido_cabeca

    def desenhar(self, tela, camera_x):
        if self.invencivel_timer > 0 and (self.invencivel_timer // 4) % 2 == 0:
            return

        r = self.rect.move(-camera_x, 0)
        pygame.draw.rect(tela, AZUL_MACACAO, (r.x + 4, r.y + r.height // 2, r.width - 8, r.height // 2))
        pygame.draw.rect(tela, VERMELHO_JOGADOR, (r.x + 2, r.y + r.height // 3, r.width - 4, r.height // 4))
        pygame.draw.rect(tela, PELE, (r.x + 4, r.y + 4, r.width - 8, 16))
        pygame.draw.rect(tela, VERMELHO_JOGADOR, (r.x + 2, r.y, r.width - 4, 6))
        aba_x = r.x + r.width - 6 if self.direcao == 1 else r.x - 2
        pygame.draw.rect(tela, VERMELHO_JOGADOR, (aba_x, r.y + 3, 8, 3))
        olho_x = r.x + r.width - 10 if self.direcao == 1 else r.x + 6
        pygame.draw.rect(tela, PRETO, (olho_x, r.y + 8, 4, 4))


class Bloco:
    def __init__(self, x, y, largura, altura, tipo="chao", item=None):
        self.rect = pygame.Rect(x, y, largura, altura)
        self.tipo = tipo
        self.item = item
        self.offset_y = 0

    def atualizar(self):
        if self.offset_y < 0:
            self.offset_y += 1

    def desenhar(self, tela, camera_x):
        r = self.rect.move(-camera_x, self.offset_y)
        if self.tipo == "chao":
            pygame.draw.rect(tela, CHAO_TERRA, r)
            pygame.draw.rect(tela, CHAO_TOPO, (r.x, r.y, r.width, 10))
        elif self.tipo == "tijolo":
            pygame.draw.rect(tela, TIJOLO, r)
            pygame.draw.rect(tela, PRETO, r, 2)
        elif self.tipo == "surpresa":
            pygame.draw.rect(tela, BLOCO_OURO, r)
            pygame.draw.rect(tela, PRETO, r, 2)
            fonte = pygame.font.SysFont("arial", 22, bold=True)
            txt = fonte.render("?", True, PRETO)
            tela.blit(txt, (r.x + r.width // 2 - txt.get_width() // 2, r.y + 4))
        elif self.tipo == "usado":
            pygame.draw.rect(tela, BLOCO_USADO, r)
            pygame.draw.rect(tela, PRETO, r, 2)


class Moeda:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y, 20, 26)
        self.base_y = y
        self.tempo = 0

    def atualizar(self):
        self.tempo += 0.1
        self.rect.y = self.base_y + math.sin(self.tempo) * 4

    def desenhar(self, tela, camera_x):
        r = self.rect.move(-camera_x, 0)
        pygame.draw.ellipse(tela, BLOCO_OURO, r)
        pygame.draw.ellipse(tela, PRETO, r, 2)


class Cogumelo:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y, 28, 28)
        self.vel_x = 2.2
        self.vel_y = 0
        self.gravidade = 0.6

    def atualizar(self, blocos):
        self.rect.x += self.vel_x
        for bloco in blocos:
            if self.rect.colliderect(bloco.rect):
                if self.vel_x > 0:
                    self.rect.right = bloco.rect.left
                    self.vel_x *= -1
                elif self.vel_x < 0:
                    self.rect.left = bloco.rect.right
                    self.vel_x *= -1

        self.vel_y += self.gravidade
        self.rect.y += self.vel_y
        for bloco in blocos:
            if self.rect.colliderect(bloco.rect):
                if self.vel_y > 0:
                    self.rect.bottom = bloco.rect.top
                    self.vel_y = 0

    def desenhar(self, tela, camera_x):
        r = self.rect.move(-camera_x, 0)
        pygame.draw.rect(tela, PELE, (r.x + 6, r.y + 14, 16, 14))
        pygame.draw.ellipse(tela, COGUMELO_COR, (r.x, r.y, 28, 18))
        pygame.draw.circle(tela, BRANCO, (r.x + 8, r.y + 8), 4)
        pygame.draw.circle(tela, BRANCO, (r.x + 20, r.y + 8), 4)


class Inimigo:
    def __init__(self, x, y, limite_esq, limite_dir):
        self.rect = pygame.Rect(x, y, 32, 30)
        self.vel_x = -2
        self.limite_esq = limite_esq
        self.limite_dir = limite_dir

    def atualizar(self):
        self.rect.x += self.vel_x
        if self.rect.left <= self.limite_esq or self.rect.right >= self.limite_dir:
            self.vel_x *= -1

    def desenhar(self, tela, camera_x):
        r = self.rect.move(-camera_x, 0)
        pygame.draw.ellipse(tela, INIMIGO_COR, (r.x, r.y, r.width, r.height - 6))
        pygame.draw.rect(tela, PRETO, (r.x + 4, r.y + r.height - 6, 8, 6))
        pygame.draw.rect(tela, PRETO, (r.x + r.width - 12, r.y + r.height - 6, 8, 6))
        pygame.draw.rect(tela, BRANCO, (r.x + 6, r.y + 8, 6, 6))
        pygame.draw.rect(tela, BRANCO, (r.x + 20, r.y + 8, 6, 6))


# --- CONSTRUÇÃO DA FASE ---
def criar_fase():
    blocos = [
        Bloco(0, 520, 900, 80, "chao"),
        Bloco(1020, 520, 800, 80, "chao"),
        Bloco(1950, 520, 1100, 80, "chao"),
        Bloco(260, 390, 40, 40, "tijolo"),
        Bloco(300, 390, 40, 40, "surpresa", item="cogumelo"),
        Bloco(340, 390, 40, 40, "tijolo"),
        Bloco(550, 320, 40, 40, "surpresa", item="moeda"),
        Bloco(720, 430, 80, 90, "chao"),
        Bloco(1150, 380, 40, 40, "tijolo"),
        Bloco(1190, 380, 40, 40, "surpresa", item="moeda"),
        Bloco(1230, 380, 40, 40, "tijolo"),
        Bloco(1450, 280, 160, 30, "tijolo"),
        Bloco(1510, 170, 40, 40, "surpresa", item="cogumelo"),
        Bloco(2300, 480, 40, 40, "tijolo"),
        Bloco(2340, 440, 40, 80, "tijolo"),
        Bloco(2380, 400, 40, 120, "tijolo"),
        Bloco(2420, 360, 40, 160, "tijolo"),
    ]

    moedas = [
        Moeda(450, 470), Moeda(490, 470),
        Moeda(940, 420), Moeda(970, 420),
        Moeda(1470, 240), Moeda(1510, 240), Moeda(1550, 240),
        Moeda(2050, 470), Moeda(2100, 470), Moeda(2150, 470),
    ]

    inimigos = [
        Inimigo(600, 490, 400, 710),
        Inimigo(1300, 490, 1050, 1780),
        Inimigo(2100, 490, 1960, 2280),
    ]

    bandeira = pygame.Rect(2750, 220, 12, 300)
    return blocos, moedas, inimigos, bandeira


# --- LOOP PRINCIPAL ASSÍNCRONO ---
async def main():
    AUDIO.tocar(AUDIO.musica_bgm, loops=-1)

    jogador = Jogador(80, 400)
    blocos, moedas, inimigos, bandeira = criar_fase()
    cogumelos = []

    pontos = 0
    camera_x = 0
    estado = "JOGANDO"
    fonte_hud = pygame.font.SysFont("arial", 24, bold=True)
    fonte_grande = pygame.font.SysFont("arial", 48, bold=True)

    while True:
        RELOGIO.tick(FPS)

        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if evento.type == pygame.KEYDOWN:
                if evento.key == pygame.K_r and estado != "JOGANDO":
                    jogador = Jogador(80, 400)
                    blocos, moedas, inimigos, bandeira = criar_fase()
                    cogumelos = []
                    pontos = 0
                    camera_x = 0
                    estado = "JOGANDO"
                    AUDIO.parar_musica()
                    AUDIO.tocar(AUDIO.musica_bgm, loops=-1)

        if estado == "JOGANDO":
            bloco_cabeca = jogador.atualizar(blocos)

            if bloco_cabeca and bloco_cabeca.tipo == "surpresa":
                bloco_cabeca.tipo = "usado"
                bloco_cabeca.offset_y = -8
                if bloco_cabeca.item == "moeda":
                    pontos += 100
                    AUDIO.tocar(AUDIO.som_moeda)
                elif bloco_cabeca.item == "cogumelo":
                    cogumelos.append(Cogumelo(bloco_cabeca.rect.x + 6, bloco_cabeca.rect.y - 30))

            for bloco in blocos:
                bloco.atualizar()

            for moeda in moedas[:]:
                moeda.atualizar()
                if jogador.rect.colliderect(moeda.rect):
                    moedas.remove(moeda)
                    pontos += 100
                    AUDIO.tocar(AUDIO.som_moeda)

            for cog in cogumelos[:]:
                cog.atualizar(blocos)
                if jogador.rect.colliderect(cog.rect):
                    cogumelos.remove(cog)
                    pontos += 500
                    jogador.mudar_tamanho(True)

            for inimigo in inimigos[:]:
                inimigo.atualizar()
                if jogador.rect.colliderect(inimigo.rect):
                    if jogador.vel_y > 0 and jogador.rect.bottom - jogador.vel_y <= inimigo.rect.top + 12:
                        inimigos.remove(inimigo)
                        jogador.vel_y = -10
                        pontos += 200
                        AUDIO.tocar(AUDIO.som_stomp)
                    elif jogador.invencivel_timer == 0:
                        if jogador.grande:
                            jogador.mudar_tamanho(False)
                        else:
                            estado = "GAME_OVER"
                            AUDIO.parar_musica()
                            AUDIO.tocar(AUDIO.som_dano)

            if jogador.rect.top > ALTURA:
                estado = "GAME_OVER"
                AUDIO.parar_musica()
                AUDIO.tocar(AUDIO.som_dano)

            if jogador.rect.colliderect(bandeira):
                pontos += 1000
                estado = "VITORIA"
                AUDIO.parar_musica()
                AUDIO.tocar(AUDIO.som_powerup)

            camera_x = max(0, jogador.rect.centerx - LARGURA // 3)

        # --- RENDERIZAÇÃO ---
        TELA.fill(CEU)

        for i in range(6):
            nx = (i * 550 - int(camera_x * 0.4)) % 3300 - 100
            pygame.draw.ellipse(TELA, BRANCO, (nx, 80 + (i % 2) * 40, 110, 40))

        for bloco in blocos:
            bloco.desenhar(TELA, camera_x)
        for moeda in moedas:
            moeda.desenhar(TELA, camera_x)
        for cog in cogumelos:
            cog.desenhar(TELA, camera_x)
        for inimigo in inimigos:
            inimigo.desenhar(TELA, camera_x)

        b_rect = bandeira.move(-camera_x, 0)
        pygame.draw.rect(TELA, BANDEIRA_MASTRO, b_rect)
        pygame.draw.polygon(TELA, BANDEIRA_COR, [
            (b_rect.right, b_rect.top + 10),
            (b_rect.right + 60, b_rect.top + 30),
            (b_rect.right, b_rect.top + 50)
        ])

        jogador.desenhar(TELA, camera_x)

        tamanho_txt = "GRANDE" if jogador.grande else "PEQUENO"
        hud = fonte_hud.render(f"PONTOS: {pontos:05d}   |   ESTADO: {tamanho_txt}", True, BRANCO)
        sombra = fonte_hud.render(f"PONTOS: {pontos:05d}   |   ESTADO: {tamanho_txt}", True, PRETO)
        TELA.blit(sombra, (22, 22))
        TELA.blit(hud, (20, 20))

        if estado == "GAME_OVER":
            msg = fonte_grande.render("GAME OVER - Pressione R", True, VERMELHO_JOGADOR)
            TELA.blit(msg, (LARGURA // 2 - msg.get_width() // 2, ALTURA // 2 - 30))
        elif estado == "VITORIA":
            msg = fonte_grande.render(f"FASE CONCLUÍDA! ({pontos} pts)", True, BLOCO_OURO)
            sub = fonte_hud.render("Pressione R para jogar novamente", True, BRANCO)
            TELA.blit(msg, (LARGURA // 2 - msg.get_width() // 2, ALTURA // 2 - 40))
            TELA.blit(sub, (LARGURA // 2 - sub.get_width() // 2, ALTURA // 2 + 20))

        pygame.display.flip()
        await asyncio.sleep(0)

asyncio.run(main())