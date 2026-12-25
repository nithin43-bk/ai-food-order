import 'dart:convert';
import 'package:http/http.dart' as http;

import 'models.dart';

class ApiService {
  // Default URL for Android Emulator pointing to localhost on your PC.
  // Switch in the app settings icon to:
  // - http://127.0.0.1:8000 for Windows/Web/Chrome
  // - http://<YOUR_PC_WIFI_IP>:8000 for a real Android phone
  String baseUrl;

  ApiService({this.baseUrl = 'http://10.0.2.2:8000'});

  String _cleanBaseUrl() => baseUrl.trim().replaceAll(RegExp(r'/$'), '');

  Future<ChatApiResponse> sendChatMessage(
    String message, {
    String? checkTime,
  }) async {
    final uri = Uri.parse('${_cleanBaseUrl()}/chat');
    final body = <String, dynamic>{'message': message};
    if (checkTime != null && checkTime.trim().isNotEmpty) {
      body['check_time'] = checkTime.trim();
    }

    final response = await http
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(body),
        )
        .timeout(const Duration(seconds: 30));

    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = decoded is Map ? (decoded['detail'] ?? 'Server error') : 'Server error';
      throw Exception(detail.toString());
    }
    return ChatApiResponse.fromJson(decoded as Map<String, dynamic>);
  }

  Future<DummyOrderReceipt> placeDummyOrder({
    required FoodOption option,
    required String location,
    required String confirmation,
    String? checkTime,
  }) async {
    final uri = Uri.parse('${_cleanBaseUrl()}/order');
    final body = <String, dynamic>{
      'restaurant_name': option.restaurantName,
      'app': option.app,
      'item_name': option.itemName,
      'quantity': option.quantity,
      'location': location.trim(),
      'confirmation': confirmation,
    };
    if (checkTime != null && checkTime.trim().isNotEmpty) {
      body['check_time'] = checkTime.trim();
    }

    final response = await http
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(body),
        )
        .timeout(const Duration(seconds: 15));

    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = decoded is Map ? (decoded['detail'] ?? 'Order failed') : 'Order failed';
      throw Exception(detail.toString());
    }
    return DummyOrderReceipt.fromJson(decoded as Map<String, dynamic>);
  }
}
