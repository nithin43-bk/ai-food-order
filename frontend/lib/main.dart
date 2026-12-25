import 'package:flutter/material.dart';

import 'api_service.dart';
import 'models.dart';

void main() {
  runApp(const AiFoodOrderApp());
}

class AiFoodOrderApp extends StatelessWidget {
  const AiFoodOrderApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'AI Food Order',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorSchemeSeed: Colors.deepOrange,
        scaffoldBackgroundColor: const Color(0xFFF7F7FA),
      ),
      home: const ChatScreen(),
    );
  }
}

class ChatMessage {
  final bool isUser;
  final String text;
  final ComparisonResult? comparison;
  final DummyOrderReceipt? receipt;
  final bool isError;

  const ChatMessage({
    required this.isUser,
    required this.text,
    this.comparison,
    this.receipt,
    this.isError = false,
  });
}

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final ApiService _api = ApiService();
  final TextEditingController _inputController = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  bool _isLoading = false;
  String _testTime = ''; // Optional HH:MM override for testing open/closed hours

  final List<ChatMessage> _messages = [
    const ChatMessage(
      isUser: false,
      text: 'Namaskara! Type what you want to eat in Kannada, English, Hindi, or Kanglish.\n'
          'Example: "eradu chicken biryani, 400 olage"\n\n'
          'Note: Dummy Swiggy & Zomato demo only — no real orders or payments.',
    ),
  ];

  final List<String> _quickPrompts = const [
    'eradu chicken biryani, 400 olage',
    'masala dosa',
    'do paneer butter masala 500 ke andar',
    'weather today?',
  ];

  @override
  void dispose() {
    _inputController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _sendMessage([String? presetText]) async {
    final text = (presetText ?? _inputController.text).trim();
    if (text.isEmpty || _isLoading) return;

    _inputController.clear();
    setState(() {
      _messages.add(ChatMessage(isUser: true, text: text));
      _isLoading = true;
    });
    _scrollToBottom();

    try {
      final response = await _api.sendChatMessage(
        text,
        checkTime: _testTime.isEmpty ? null : _testTime,
      );
      setState(() {
        _messages.add(
          ChatMessage(
            isUser: false,
            text: response.replyMessage,
            comparison: response.comparison,
          ),
        );
      });
    } catch (e) {
      setState(() {
        _messages.add(
          ChatMessage(
            isUser: false,
            text: 'Could not reach backend (${_api.baseUrl}).\nError: $e',
            isError: true,
          ),
        );
      });
    } finally {
      setState(() => _isLoading = false);
      _scrollToBottom();
    }
  }

  Future<void> _openSettingsDialog() async {
    final urlController = TextEditingController(text: _api.baseUrl);
    final timeController = TextEditingController(text: _testTime);

    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Backend Settings'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: urlController,
              decoration: const InputDecoration(
                labelText: 'FastAPI Base URL',
                helperText: 'Emulator: http://10.0.2.2:8000 | Web/PC: http://127.0.0.1:8000',
                helperMaxLines: 2,
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: timeController,
              decoration: const InputDecoration(
                labelText: 'Optional Test Time (HH:MM)',
                hintText: 'e.g. 23:55 or leave empty',
                border: OutlineInputBorder(),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              setState(() {
                _api.baseUrl = urlController.text.trim();
                _testTime = timeController.text.trim();
              });
              Navigator.pop(ctx);
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
  }

  Future<void> _openConfirmOrderSheet(FoodOption option) async {
    final locationController = TextEditingController();
    String? validationError;
    bool placing = false;

    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheetContext) => StatefulBuilder(
        builder: (ctx, setSheetState) {
          final bottomInset = MediaQuery.of(ctx).viewInsets.bottom;
          return Padding(
            padding: EdgeInsets.fromLTRB(16, 8, 16, 16 + bottomInset),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Confirm Dummy Order',
                  style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 4),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  decoration: BoxDecoration(
                    color: Colors.amber.shade100,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: const Text(
                    'Demo mode: No real order, no real payment.',
                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  '${option.itemName} × ${option.quantity}',
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                ),
                Text('${option.restaurantName} • ${option.app}'),
                const SizedBox(height: 6),
                Text(
                  'Subtotal: Rs.${option.subtotal.toStringAsFixed(2)}  |  '
                  'Fee: Rs.${option.deliveryFee.toStringAsFixed(2)}  |  '
                  'Tax: Rs.${option.tax.toStringAsFixed(2)}  |  '
                  'Discount: -Rs.${option.discount.toStringAsFixed(2)}',
                  style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                ),
                const SizedBox(height: 4),
                Text(
                  'Total: Rs.${option.total.toStringAsFixed(2)}',
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.bold,
                    color: Colors.deepOrange,
                  ),
                ),
                const SizedBox(height: 14),
                TextField(
                  controller: locationController,
                  decoration: InputDecoration(
                    labelText: 'Delivery Location *',
                    hintText: 'e.g. BTM Layout 2nd Stage, Bengaluru',
                    prefixIcon: const Icon(Icons.location_on_outlined),
                    errorText: validationError,
                    border: const OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 16),
                const Text(
                  'Do you confirm placing this dummy order?',
                  style: TextStyle(fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: placing ? null : () => Navigator.pop(ctx),
                        child: const Text('No, Cancel'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: FilledButton(
                        onPressed: placing
                            ? null
                            : () async {
                                final loc = locationController.text.trim();
                                if (loc.isEmpty) {
                                  setSheetState(() {
                                    validationError = 'Please enter delivery location';
                                  });
                                  return;
                                }
                                setSheetState(() {
                                  validationError = null;
                                  placing = true;
                                });
                                try {
                                  final receipt = await _api.placeDummyOrder(
                                    option: option,
                                    location: loc,
                                    confirmation: 'Yes',
                                    checkTime: _testTime.isEmpty ? null : _testTime,
                                  );
                                  if (!mounted) return;
                                  Navigator.pop(ctx);
                                  setState(() {
                                    _messages.add(
                                      ChatMessage(
                                        isUser: false,
                                        text: 'Dummy order confirmed!',
                                        receipt: receipt,
                                      ),
                                    );
                                  });
                                  _scrollToBottom();
                                } catch (e) {
                                  setSheetState(() {
                                    validationError = e.toString();
                                    placing = false;
                                  });
                                }
                              },
                        child: placing
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: Colors.white,
                                ),
                              )
                            : const Text('Yes, Order'),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('AI Food Order', style: TextStyle(fontWeight: FontWeight.bold)),
            Text(
              'Dummy Swiggy & Zomato Comparator',
              style: TextStyle(fontSize: 11),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Backend settings',
            icon: const Icon(Icons.settings_outlined),
            onPressed: _openSettingsDialog,
          ),
        ],
      ),
      body: Column(
        children: [
          // Chat messages list
          Expanded(
            child: ListView.builder(
              controller: _scrollController,
              padding: const EdgeInsets.all(12),
              itemCount: _messages.length + (_isLoading ? 1 : 0),
              itemBuilder: (context, index) {
                if (index == _messages.length) {
                  return const Padding(
                    padding: EdgeInsets.all(12),
                    child: Align(
                      alignment: Alignment.centerLeft,
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          ),
                          SizedBox(width: 10),
                          Text('Searching Swiggy & Zomato...'),
                        ],
                      ),
                    ),
                  );
                }

                final msg = _messages[index];
                return Column(
                  crossAxisAlignment: msg.isUser
                      ? CrossAxisAlignment.end
                      : CrossAxisAlignment.start,
                  children: [
                    _buildBubble(msg),
                    if (msg.comparison != null) ...[
                      const SizedBox(height: 8),
                      _buildComparisonSection(msg.comparison!),
                    ],
                    if (msg.receipt != null) ...[
                      const SizedBox(height: 8),
                      _buildReceiptCard(msg.receipt!),
                    ],
                    const SizedBox(height: 12),
                  ],
                );
              },
            ),
          ),

          // Quick prompt chips
          SizedBox(
            height: 42,
            child: ListView.separated(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              scrollDirection: Axis.horizontal,
              itemCount: _quickPrompts.length,
              separatorBuilder: (_, __) => const SizedBox(width: 8),
              itemBuilder: (_, i) => ActionChip(
                label: Text(_quickPrompts[i], style: const TextStyle(fontSize: 12)),
                onPressed: () => _sendMessage(_quickPrompts[i]),
              ),
            ),
          ),

          // Message input bar
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 10),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _inputController,
                      textInputAction: TextInputAction.send,
                      onSubmitted: (_) => _sendMessage(),
                      decoration: InputDecoration(
                        hintText: 'Type in Kannada, English, Hindi, or Kanglish...',
                        filled: true,
                        fillColor: Colors.white,
                        contentPadding: const EdgeInsets.symmetric(
                          horizontal: 14,
                          vertical: 12,
                        ),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(24),
                          borderSide: BorderSide(color: Colors.grey.shade300),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FloatingActionButton.small(
                    onPressed: _isLoading ? null : () => _sendMessage(),
                    child: const Icon(Icons.send),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildBubble(ChatMessage msg) {
    final bg = msg.isError
        ? Colors.red.shade50
        : msg.isUser
            ? Colors.deepOrange
            : Colors.white;
    final fg = msg.isError
        ? Colors.red.shade900
        : msg.isUser
            ? Colors.white
            : Colors.black87;

    return Container(
      constraints: BoxConstraints(
        maxWidth: MediaQuery.of(context).size.width * 0.85,
      ),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(16),
        boxShadow: const [
          BoxShadow(color: Colors.black12, blurRadius: 2, offset: Offset(0, 1)),
        ],
      ),
      child: Text(msg.text, style: TextStyle(color: fg, height: 1.35)),
    );
  }

  Widget _buildComparisonSection(ComparisonResult comparison) {
    if (comparison.options.isEmpty) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (comparison.skippedClosed > 0)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Text(
                'Skipped ${comparison.skippedClosed} closed restaurant(s)',
                style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
              ),
            ),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Text(
                'No open restaurants found for "${comparison.query}" right now.\n'
                'Try: chicken biryani, palav, fried rice, pizza, burger — or set test time like 09:00 for breakfast dishes.',
              ),
            ),
          ),
        ],
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (!comparison.exactMatch)
          _buildNoticeBanner(
            'Exact item not found. Showing close alternatives.',
            Colors.orange.shade100,
          ),
        if (comparison.budget != null && !comparison.budgetMet)
          _buildNoticeBanner(
            'Nothing fits within Rs.${comparison.budget!.toStringAsFixed(0)}. Showing closest options above budget.',
            Colors.amber.shade100,
          ),
        if (comparison.skippedClosed > 0)
          Padding(
            padding: const EdgeInsets.only(bottom: 6),
            child: Text(
              'Skipped ${comparison.skippedClosed} closed restaurant(s)',
              style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
            ),
          ),
        ...comparison.options.map(_buildOptionCard),
      ],
    );
  }

  Widget _buildNoticeBanner(String text, Color color) {
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: color,
        borderRadius: BorderRadius.circular(10),
      ),
      child: Text(
        text,
        style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
      ),
    );
  }

  Widget _buildOptionCard(FoodOption option) {
    final isSwiggy = option.app.toLowerCase() == 'swiggy';
    final appColor = isSwiggy ? Colors.deepOrange : Colors.red.shade700;

    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      elevation: 1.5,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Top badges: category label + app name
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: Colors.deepOrange.shade50,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    option.valueScore != null
                        ? '${option.label} (${option.valueScore})'
                        : option.label,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      color: Colors.deepOrange.shade800,
                    ),
                  ),
                ),
                const Spacer(),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: appColor,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    option.app,
                    style: const TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.bold,
                      color: Colors.white,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),

            // Restaurant + Dish
            Text(
              option.restaurantName,
              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
            ),
            Text(
              '${option.itemName} × ${option.quantity}  •  ${option.veg ? "VEG" : "NON-VEG"}',
              style: TextStyle(color: Colors.grey.shade800),
            ),
            const SizedBox(height: 6),

            // Price breakdown
            Text(
              'Rs.${option.price.toStringAsFixed(0)} × ${option.quantity} = Rs.${option.subtotal.toStringAsFixed(0)}  '
              '+ Fee Rs.${option.deliveryFee.toStringAsFixed(0)}  '
              '+ Tax (${option.taxPercent.toStringAsFixed(0)}%) Rs.${option.tax.toStringAsFixed(2)}  '
              '- Discount Rs.${option.discount.toStringAsFixed(0)}',
              style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
            ),
            const SizedBox(height: 6),

            // Rating, time, hours
            Wrap(
              spacing: 12,
              runSpacing: 4,
              children: [
                Text(
                  '★ ${option.rating} (${option.numRatings})',
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                ),
                Text(
                  '${option.deliveryTimeMins} mins',
                  style: const TextStyle(fontSize: 12),
                ),
                Text(
                  option.openingHours,
                  style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                ),
              ],
            ),
            const SizedBox(height: 10),

            // Total + Order button
            Row(
              children: [
                Text(
                  'Total: Rs.${option.total.toStringAsFixed(2)}',
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: Colors.deepOrange,
                  ),
                ),
                const Spacer(),
                FilledButton.tonal(
                  onPressed: () => _openConfirmOrderSheet(option),
                  child: const Text('Select & Order'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildReceiptCard(DummyOrderReceipt receipt) {
    return Card(
      color: Colors.green.shade50,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: Colors.green.shade300),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.check_circle, color: Colors.green.shade700),
                const SizedBox(width: 8),
                Text(
                  receipt.orderId,
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: Colors.green.shade900,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text('${receipt.itemName} × ${receipt.quantity}'),
            Text('${receipt.restaurantName} [${receipt.app}]'),
            Text('Deliver to: ${receipt.location}'),
            Text('Total: Rs.${receipt.total.toStringAsFixed(2)}'),
            Text(
              '${receipt.status} • ${receipt.paymentStatus}',
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: Colors.green.shade800,
              ),
            ),
            Text(
              'Time: ${receipt.placedAt}',
              style: TextStyle(fontSize: 11, color: Colors.grey.shade700),
            ),
          ],
        ),
      ),
    );
  }
}
