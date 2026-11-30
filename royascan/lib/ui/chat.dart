import 'package:material_ui/material_ui.dart';
import 'package:speech_to_text/speech_to_text.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../core/i18n.dart';
import '../core/server_config.dart';
import '../data/db.dart';
import '../data/prefs.dart';
import '../services/device.dart';
import 'cafetoncio.dart';
import 'theme.dart';

/// Chat con Cafetoncio: con internet usa un modelo de IA gratuito (a través del servidor, que guarda la clave);
/// sin internet, Cafetoncio duerme y recuerda que el diagnóstico funciona igual.
/// Voz: Cafetoncio lee sus respuestas (voz del celular) y el agricultor puede dictar su pregunta con el micrófono.
class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _Msg {
  _Msg(this.mine, this.text);

  final bool mine;
  final String text;
}

class _ChatScreenState extends State<ChatScreen> {
  final _msgs = <_Msg>[];
  final _input = TextEditingController();
  final _scroll = ScrollController();
  bool _thinking = false;
  bool _speak = true; // Cafetoncio lee en voz alta sus respuestas
  final _stt = SpeechToText();
  bool _sttReady = false;
  bool _listening = false;

  @override
  void dispose() {
    Voice.stop();
    _stt.cancel();
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  /// Dictado: transcribe mientras habla y envía solo al terminar.
  Future<void> _mic() async {
    if (_listening) {
      await _stt.stop();
      return;
    }
    await Voice.stop();
    _sttReady =
        _sttReady ||
        await _stt.initialize(
          onStatus: (s) {
            if (!mounted) return;
            if (s == 'done' || s == 'notListening')
              setState(() => _listening = false);
          },
          onError: (_) {
            if (mounted) setState(() => _listening = false);
          },
        );
    if (!_sttReady) {
      if (mounted)
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(I18n.t('chat_no_mic'))));
      return;
    }
    setState(() => _listening = true);
    await _stt.listen(
      localeId: I18n.lang.value == 'en' ? 'en_US' : 'es_PE',
      listenOptions: SpeechListenOptions(
        partialResults: true,
        cancelOnError: true,
      ),
      onResult: (r) {
        _input.text = r.recognizedWords;
        if (r.finalResult && r.recognizedWords.trim().isNotEmpty) _send();
      },
    );
  }

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _thinking) return;
    _input.clear();
    setState(() {
      _msgs.add(_Msg(true, text));
      _thinking = true;
    });
    _toBottom();
    String reply;
    try {
      final last = (await AppDb.all()).firstOrNull;
      final res = await Supabase.instance.client.functions.invoke(
        'cafetoncio',
        body: {
          'mensaje': text,
          'idioma': I18n.lang.value,
          'nombre': Prefs.farmerName,
          'historial': _msgs
              .take(_msgs.length - 1)
              .map(
                (m) => {
                  'rol': m.mine ? 'agricultor' : 'cafetoncio',
                  'texto': m.text,
                },
              )
              .toList(),
          if (last != null)
            'diagnostico': {
              'estado': last.state,
              'nivel': last.level,
              'pct': last.pct.toStringAsFixed(1),
            },
        },
      );
      reply =
          ((res.data as Map?)?['respuesta'] as String?) ?? I18n.t('chat_error');
    } catch (_) {
      reply = I18n.t('chat_error');
    }
    if (!mounted) return;
    setState(() {
      _msgs.add(_Msg(false, reply));
      _thinking = false;
    });
    _toBottom();
    if (_speak) Voice.say(reply);
  }

  void _toBottom() => WidgetsBinding.instance.addPostFrameCallback((_) {
    if (_scroll.hasClients) {
      _scroll.animateTo(
        _scroll.position.maxScrollExtent,
        duration: const Duration(milliseconds: 250),
        curve: Curves.easeOut,
      );
    }
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(I18n.t('home_chat')),
        actions: [
          IconButton(
            iconSize: 30,
            tooltip: I18n.t(_speak ? 'chat_voice_on' : 'chat_voice_off'),
            icon: Icon(_speak ? Icons.volume_up : Icons.volume_off),
            onPressed: () {
              setState(() => _speak = !_speak);
              if (!_speak) Voice.stop();
            },
          ),
        ],
      ),
      body: StreamBuilder<bool>(
        stream: Net.online,
        builder: (_, snap) {
          final offline = snap.data == false;
          if (offline || !serverConfigured) {
            return Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Cafetoncio(
                    size: 180,
                    mood: offline ? CafeMood.sleeping : CafeMood.happy,
                  ),
                  const SizedBox(height: 20),
                  SpeechBubble(
                    offline ? I18n.t('cafe_sleep') : I18n.t('chat_soon'),
                  ),
                ],
              ),
            );
          }
          return Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                child: CafeSays(
                  _msgs.isEmpty
                      ? I18n.t('chat_hello', {'name': Prefs.farmerName})
                      : I18n.t('cafe_wifi'),
                  mood: _thinking ? CafeMood.talking : CafeMood.happy,
                  size: 80,
                ),
              ),
              Expanded(
                child: ListView.builder(
                  controller: _scroll,
                  padding: const EdgeInsets.all(16),
                  itemCount: _msgs.length + (_thinking ? 1 : 0),
                  itemBuilder: (_, i) {
                    if (i == _msgs.length) {
                      return const Align(
                        alignment: Alignment.centerLeft,
                        child: Padding(
                          padding: EdgeInsets.all(8),
                          child: Text('…', style: TextStyle(fontSize: 28)),
                        ),
                      );
                    }
                    final m = _msgs[i];
                    return Align(
                      alignment: m.mine
                          ? Alignment.centerRight
                          : Alignment.centerLeft,
                      child: Container(
                        constraints: BoxConstraints(
                          maxWidth: MediaQuery.of(context).size.width * 0.8,
                        ),
                        margin: const EdgeInsets.symmetric(vertical: 5),
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: m.mine ? AppColors.green : Colors.white,
                          borderRadius: BorderRadius.circular(18),
                          border: m.mine
                              ? null
                              : Border.all(color: AppColors.beanLight),
                        ),
                        child: m.mine
                            ? Text(
                                m.text,
                                style: const TextStyle(
                                  fontSize: 18,
                                  color: Colors.white,
                                ),
                              )
                            : Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    m.text,
                                    style: const TextStyle(
                                      fontSize: 18,
                                      color: AppColors.ink,
                                    ),
                                  ),
                                  Align(
                                    alignment: Alignment.centerRight,
                                    child: IconButton(
                                      iconSize: 28,
                                      color: AppColors.green,
                                      icon: const Icon(Icons.volume_up),
                                      onPressed: () => Voice.say(m.text),
                                    ),
                                  ),
                                ],
                              ),
                      ),
                    );
                  },
                ),
              ),
              SafeArea(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _input,
                          style: const TextStyle(fontSize: 18),
                          textInputAction: TextInputAction.send,
                          onSubmitted: (_) => _send(),
                          decoration: InputDecoration(
                            hintText: I18n.t(
                              _listening ? 'chat_listening' : 'chat_hint',
                            ),
                            filled: true,
                            fillColor: Colors.white,
                            border: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(24),
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      IconButton.filled(
                        iconSize: 30,
                        onPressed: _thinking ? null : _mic,
                        icon: Icon(_listening ? Icons.stop : Icons.mic),
                        style: IconButton.styleFrom(
                          backgroundColor: _listening
                              ? Colors.red
                              : AppColors.bean,
                        ),
                      ),
                      const SizedBox(width: 6),
                      IconButton.filled(
                        iconSize: 30,
                        onPressed: _thinking ? null : _send,
                        icon: const Icon(Icons.send),
                        style: IconButton.styleFrom(
                          backgroundColor: AppColors.green,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
