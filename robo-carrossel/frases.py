"""Banco de frases da série "achado nos detalhes". A IA não inventa: só escolhe as que são verdade na foto e aponta o lugar.
Cada tipo: regex do nome, frases de capa, comentários sobre detalhes visíveis, qualidades e fechamento."""
GERAIS = ["cor neutra que combina com tudo", "olha esse acabamento", "tamanho que cabe em cantinho", "linhas bem delicadas", "detalhe que faz diferença"]
CHECKS = ["delicado", "discreto", "charmoso", "compacto", "clássico", "moderno", "dobrável", "leve de olhar", "aconchegante"]
TIPOS = [
    (r"mini mop|rodinho de pia", ["o mini mop mais lindinho!", "até o mop de pia pode ser bonito", "o mop que cabe na mão"],
     ["dobra bem aqui", "toque de cobre no branco", "fininho e discreto", "cabo com vãozinho pra pendurar", "larguinho pra passar na pia", "branco que some na cozinha", "cabe do lado da torneira"], ["a pia agradece", "bonito até à vista"]),
    (r"garrafa|copo termico|caneca", ["a garrafa que vai com você", "o cafézinho merece isso", "companheira de mesa e de bolsa"],
     ["tampa com alcinha", "aro em inox à mostra", "cor lisinha e sóbria", "fininha pra segurar", "alça pra levar no dedo", "bico embutido na tampa", "canudo que já vem junto", "desenho delicado na lateral"], ["cabe na sua rotina", "pra levar pra todo canto"]),
    (r"cesto|cesta|cachepot", ["o cesto que esconde a bagunça", "o cesto que virou decoração", "bagunça guardada com charme"],
     ["trancinha feita de corda", "trama com cara de feito à mão", "alcinhas pra carregar", "vem com tampa", "forrinho de tecido por dentro", "cor natural que aquece a sala", "boca larguinha", "fica lindo com planta", "ripinhas aparentes"], ["deixa o canto mais vivo", "tudo no seu lugar"]),
    (r"abajur|luminaria", ["o abajur que aquece o quarto", "a luz que faltava no quarto", "o cantinho pede esse abajur"],
     ["a luz passa pelos vãos", "cúpula clarinha", "madeira que aquece o quarto", "base que já é decoração", "ripinhas curvas, que charme", "luz amarelinha de fim de tarde", "pezinho delicado", "cabe no criado-mudo", "botãozinho à mão"], ["deixa o quarto com cara de ninho", "boa noite com luz baixinha"]),
    (r"umidificador|difusor|aromatizador", ["o cheirinho de casa cuidada", "pequeno, lindo e cheiroso", "o cantinho do cheiro bom"],
     ["névoa bem fininha", "parece um enfeite", "varetinhas à mostra", "luzinha suave", "vidro que deixa ver o líquido", "tampinha em tom de madeira", "cabe na mesinha", "redondinho e delicado"], ["um respiro no fim do dia", "pra deixar perto da cama"]),
    (r"\bvaso\b|arranjo|flores artificiais", ["o vaso que muda a mesa", "até vazio ele é lindo", "o detalhe que a sala pedia"],
     ["curvas bem suaves", "textura que dá vontade de tocar", "boca estreita pra poucos ramos", "cor clarinha que combina", "relevo delicado", "fica lindo sozinho", "florzinhas que não murcham", "base larguinha"], ["a mesa agradece", "bonito em qualquer canto"]),
    (r"saboneteira|dispenser|porta sabao", ["a pia com cara de hotel", "adeus, embalagem feia na pia", "o banheiro merece esse detalhe"],
     ["bico em tom de cobre", "bico dourado, que charme", "bico pretinho e discreto", "vidro que mostra o sabonete", "bandejinha pra juntar tudo", "cantinho da esponja", "linhas em relevo", "cor que combina com a bancada"], ["a pia fica outra", "banheiro com cara de spa"]),
    (r"mixer|espumador|mini processador|batedor", ["o cafézinho com espuma em casa", "pequeno ajudante de cozinha", "cabe na gaveta e no coração"],
     ["batedor que troca", "carrega com cabo usb", "cabe na palma da mão", "botões bem na frente", "pretinho e discreto", "copinho transparente", "lâminas à mostra", "luzinha que mostra a carga"], ["a cozinha agradece", "café da tarde caprichado"]),
    (r"almofada", ["a almofada que abraça o sofá", "o sofá pedia essa cor", "um carinho no sofá"],
     ["textura que dá vontade de tocar", "franjinhas na borda", "listras delicadas", "cor que aquece a sala", "costurinha aparente", "botãozinhos charmosos", "fofinha de ver", "relevo em trança"], ["sofá novo sem trocar o sofá", "cantinho mais gostoso"]),
    (r"panela|frigideira|bule|chaleira", ["a panela que fica no fogão", "linda até fora do armário", "a cozinha ganhou charme"],
     ["cabo com cara de madeira", "tampa de vidro pra espiar", "cor cremosinha", "pontinhos na cerâmica", "biquinho pra servir", "alça que combina", "cabe na mesa também", "puxador de madeirinha"], ["deixa a cozinha mais gostosa", "bonita na mesa também"]),
]
